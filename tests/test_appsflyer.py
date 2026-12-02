"""AppsFlyer parser and snapshot race checks, using only in-memory services."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import mirror
import test_mirror as contract
from examples.fixture_adapter import MemoryGitHub, MemoryHttp, archive_bytes, seed

SHA_A, SHA_B = "a" * 40, "b" * 40
TOOLING = None


def setUpModule():
    global TOOLING
    contract.setUpModule()
    TOOLING = contract.TOOLING


def source_archive(sha=SHA_A, version="7.0.42", **kwargs):
    return archive_bytes(mirror.PACKAGE_NAME, version, root="appsflyer-unity-plugin-" + sha, **kwargs)


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.github = MemoryGitHub()
        self.destination_http = MemoryHttp(self.github)
        self.source = Mock()
        self.source.api.side_effect = [{"sha": SHA_A}, [{"name":"v7.0.42","commit":{"sha":SHA_A}}]]
        self.http = Mock()
        self.http.get.side_effect = self.download
        self.archives = {SHA_A: source_archive()}
        self.adapter = mirror.AppsFlyer(TOOLING, self.source, self.http, self.temp.name)
        self.producer = mirror.Producer(TOOLING, self.github, self.destination_http)

    def download(self, url, **kwargs):
        sha = url.rsplit("/", 1)[-1]
        data = self.archives[sha]
        return mirror.ReadResult(data, url, 404 if data is None else 200)

    def run_adapter(self):
        receipt = Path(self.temp.name) / "receipt.json"
        summary = Path(self.temp.name) / "summary.md"
        with patch("sys.stderr", new_callable=io.StringIO):
            code = mirror.run(self.adapter.packages, self.producer, receipt, summary, source_refs=self.adapter.events)
        return code, json.loads(receipt.read_bytes())

    def test_mutable_branch_race_uses_only_resolved_sha(self):
        def moving(url, **kwargs):
            self.assertTrue(url.endswith("/" + SHA_A))
            self.assertNotIn("refs/", url)
            # Mutable branch is now 7.0.43, but SHA A remains 7.0.42.
            self.archives[SHA_B] = source_archive(SHA_B, "7.0.43")
            return self.download(url, **kwargs)
        self.http.get.side_effect = moving
        code, receipt = self.run_adapter()
        self.assertEqual(code, 0)
        self.assertEqual(receipt["summary"]["mirrored"], 1)
        self.assertEqual(set(self.github.releases), {"7.0.42"})
        blob = next(iter(self.github.blobs.values()))
        path = Path(self.temp.name) / "output.tgz"; path.write_bytes(blob)
        files = TOOLING[2].read_archive(path)
        self.assertEqual(json.loads(files["package.json"])["version"], "7.0.42")
        self.assertEqual(files["Runtime/Vendor.cs"], b"// Vendor bytes stay unchanged.\n")
        self.assertEqual(receipt["packages"][0]["provenance"]["sha"], SHA_A)
        self.assertEqual(receipt["sourceRefs"][0]["sourceDigest"], "sha256:" + hashlib.sha256(self.archives[SHA_A]).hexdigest())
        self.source.api.assert_any_call(f"repos/{mirror.SOURCE}/commits/upm")
        self.http.get.assert_called_once()

    def test_all_stable_tags_duplicate_versions_and_non_upm(self):
        sha_c = "c" * 40
        self.source.api.side_effect = [{"sha": SHA_A}, [
            {"name":"v7.0.42", "commit":{"sha":SHA_A}},
            {"name":"v6.2.6", "commit":{"sha":SHA_B}},
            {"name":"v1.0.0", "commit":{"sha":sha_c}},
            {"name":"v7.0.43-rc1"}, {"name":"v7.0.42-Strict"}]]
        self.archives[SHA_B] = source_archive(SHA_B, "6.2.6")
        self.archives[sha_c] = source_archive(sha_c, extra={"package.json":b""})
        # A non-UPM tag lacks its root manifest.
        import tarfile
        output=io.BytesIO()
        with tarfile.open(fileobj=output,mode="w:gz") as tar:
            info=tarfile.TarInfo("appsflyer-unity-plugin-"+sha_c+"/README.md")
            info.size=1; tar.addfile(info,io.BytesIO(b"x"))
        self.archives[sha_c]=output.getvalue()
        code, receipt = self.run_adapter()
        self.assertEqual(code,0)
        self.assertEqual(set(self.github.releases), {"7.0.42", "6.2.6"})
        self.assertEqual([x["state"] for x in receipt["sourceRefs"]], ["discovered","duplicate-version","discovered","not-upm"])
        self.assertEqual(self.http.get.call_count, 3)

    def test_historical_other_package_is_reported_and_scan_continues(self):
        self.source.api.side_effect=[{"sha":SHA_A},[
            {"name":"v6.17.1","commit":{"sha":SHA_B}},
            {"name":"v6.2.6","commit":{"sha":"c"*40}}]]
        self.archives[SHA_B]=source_archive(SHA_B, manifest={"name":"com.appsflyer.unity","version":"6.17.1","license":"MIT"})
        self.archives["c"*40]=source_archive("c"*40,"6.2.6")
        code,receipt=self.run_adapter()
        self.assertEqual(code,0)
        self.assertEqual(set(self.github.releases),{"7.0.42","6.2.6"})
        self.assertEqual(receipt["sourceRefs"][1]["state"],"other-package")
        self.assertEqual(receipt["sourceRefs"][1]["name"],"com.appsflyer.unity")
        self.assertEqual(receipt["packages"][0]["provenance"]["license"],"MIT")

    def test_confirmed_tag404_records_unavailable(self):
        self.source.api.side_effect = [{"sha": SHA_A}, [{"name":"v6.0.0", "commit":{"sha":SHA_B}}]]
        self.archives[SHA_B] = None
        code, receipt = self.run_adapter()
        self.assertEqual(code,0)
        self.assertEqual(receipt["summary"]["404"],1)
        self.assertEqual(receipt["sourceRefs"][1]["status"],404)
        self.assertNotIn("6.0.0",self.github.releases)

    def test_branch404_and_missing_manifest_stop_before_writes(self):
        import tarfile
        output=io.BytesIO()
        with tarfile.open(fileobj=output,mode="w:gz") as tar:
            item=tarfile.TarInfo("appsflyer-unity-plugin-"+SHA_A+"/file"); item.size=1
            tar.addfile(item,io.BytesIO(b"x"))
        for data in (None,output.getvalue()):
            with self.subTest(data=data is None):
                self.source.api.side_effect=[{"sha":SHA_A},[{"name":"v7.0.42","commit":{"sha":SHA_A}}]]
                self.adapter.events.clear(); self.archives[SHA_A]=data
                code, receipt=self.run_adapter()
                self.assertEqual(code,1)
                self.assertEqual(self.github.writes,[])
                self.assertEqual(receipt["errors"][0]["code"],"E_SOURCE_SCHEMA")

    def test_schema_and_rate_limit_errors_never_publish(self):
        for rows in ({"unexpected":[]},[{"name":"v7.0.1","commit":{"sha":"upm"}}],
                     [{"name":"v01.0.0","commit":{"sha":SHA_B}}]):
            with self.subTest(rows=rows):
                self.source.api.side_effect=[{"sha":SHA_A}, rows]
                code, receipt=self.run_adapter()
                self.assertEqual(code,1); self.assertEqual(self.github.writes,[])
        self.source.api.side_effect=mirror.MirrorError("E_GH_HTTP","rate limited",status=429,stderr="upstream diagnostic",headers={"retry-after":"30"})
        code, receipt=self.run_adapter()
        self.assertEqual(code,1)
        self.assertEqual(receipt["errors"][0]["status"],429)
        self.assertIn("upstream diagnostic",receipt["errors"][0]["stderr"])
        self.assertEqual(self.github.writes,[])

    def test_corrupt_oversize_wrong_sha_path_and_manifest_stop_all_writes(self):
        invalid=[b"broken",source_archive(SHA_B),source_archive(extra={"../escape":b"x"}),
                 source_archive(manifest={"name":[],"version":"7.0.42"}),
                 source_archive(extra={"package.json":b"{}"}),
                 source_archive(extra={"folder":b"x","folder/child":b"y"})]
        for data in invalid:
            with self.subTest(digest=hashlib.sha256(data).hexdigest()):
                self.source.api.side_effect=[{"sha":SHA_A},[{"name":"v7.0.42","commit":{"sha":SHA_A}}]]
                self.archives[SHA_A]=data
                code, receipt=self.run_adapter()
                self.assertEqual(code,1); self.assertEqual(self.github.writes,[])
                self.assertEqual(receipt["errors"][0]["code"],"E_ARCHIVE")
        for key,limit in [("MAX_FILES",1),("MAX_FILE_BYTES",8),("MAX_TOTAL_BYTES",100),("MAX_ARCHIVE_BYTES",1)]:
            with self.subTest(budget=key),patch.object(TOOLING[0],key,limit):
                with self.assertRaises(mirror.MirrorError): self.adapter.snapshot(source_archive(),SHA_A)

    def test_same_version_different_sha_keeps_one_and_reports_both(self):
        self.source.api.side_effect=[{"sha":SHA_A},[{"name":"v7.0.42","commit":{"sha":SHA_B}}]]
        self.archives[SHA_B]=source_archive(SHA_B)
        code, receipt=self.run_adapter()
        self.assertEqual(code,0)
        self.assertEqual(receipt["summary"]["discovered"],1)
        self.assertEqual(receipt["sourceRefs"][1]["state"],"duplicate-version")
        self.assertEqual(self.http.get.call_count,2)

    def test_cache_and_empty_tag_schema_fail_before_writes(self):
        with patch.object(mirror,"MAX_CACHE_BYTES",1):
            code,receipt=self.run_adapter()
        self.assertEqual(code,1)
        self.assertEqual(receipt["errors"][0]["code"],"E_BUDGET")
        self.assertEqual(self.github.writes,[])
        self.source.api.side_effect=[{"sha":SHA_A},[]]
        with self.assertRaises(mirror.MirrorError): self.adapter.refs()

    def test_source_symlink_duplicate_and_gzip_bomb_are_rejected(self):
        import tarfile
        for kind in ("symlink","duplicate"):
            stream=io.BytesIO()
            with tarfile.open(fileobj=stream,mode="w:gz") as tar:
                item=tarfile.TarInfo("appsflyer-unity-plugin-"+SHA_A+"/file")
                if kind=="symlink":
                    item.type=tarfile.SYMTYPE;item.linkname="../escape";tar.addfile(item)
                else:
                    item.size=1;tar.addfile(item,io.BytesIO(b"x"));tar.addfile(item,io.BytesIO(b"x"))
            with self.assertRaises(mirror.MirrorError):self.adapter.snapshot(stream.getvalue(),SHA_A)
        with patch.object(TOOLING[0],"MAX_TOTAL_BYTES",100):
            with self.assertRaises(mirror.MirrorError):self.adapter.snapshot(gzip.compress(b"x"*1000),SHA_A)

    def test_existing_historical_archive_keeps_exact_bytes(self):
        item=list(self.adapter.packages())[0]
        historical=archive_bytes(mirror.PACKAGE_NAME,"7.0.42",extra={"historical":b"bytes"})
        from dataclasses import replace
        seed(self.github,replace(item,read=lambda:mirror.ReadResult(historical,item.provenance.url,200)))
        before=dict(self.github.blobs)
        state, info=self.producer.publish(item)
        self.assertEqual(state,"existing")
        self.assertEqual(before,self.github.blobs)
        self.assertEqual(self.github.writes,[])
        self.assertEqual(info["digest"],"sha256:"+hashlib.sha256(historical).hexdigest())

    def test_corrupt_existing_asset_receipt_identifies_asset_without_write(self):
        item=list(self.adapter.packages())[0]
        seed(self.github,item)
        asset=self.github.releases[item.version]["assets"][0]
        asset["digest"]="sha256:"+"0"*64
        with self.assertRaises(mirror.MirrorError) as caught:self.producer.publish(item)
        self.assertEqual(mirror.error_info(caught.exception)["assetId"],asset["id"])
        self.assertEqual(self.github.writes,[])

    def test_partial_upload_then_resume_uses_same_snapshot(self):
        item=list(self.adapter.packages())[0]
        upload=self.github.upload
        self.github.upload=Mock(side_effect=mirror.MirrorError("E_GH_WRITE","502",status=502))
        with self.assertRaises(mirror.MirrorError): self.producer.publish(item)
        self.github.upload.assert_called_once()
        self.github.upload=upload
        self.assertEqual(self.producer.publish(item)[0],"mirrored")
        self.assertEqual(len([w for w in self.github.writes if w[0]=="create"]),1)

    def test_pagination_scans_all_tags_and_rejects_repeated_pages(self):
        first=[{"name":f"ignored-{i}"} for i in range(100)]
        self.source.api.side_effect=[{"sha":SHA_A},first,[{"name":"v6.0.0","commit":{"sha":SHA_B}}]]
        refs=self.adapter.refs()
        self.assertEqual(refs[-1],("refs/tags/v6.0.0",SHA_B))
        self.assertIn("page=2",self.source.api.call_args.args[0])
        self.source.api.side_effect=[{"sha":SHA_A},first,first]
        with self.assertRaises(mirror.MirrorError):self.adapter.refs()


if __name__ == "__main__":
    try:
        unittest.main()
    except Exception as error:
        print(mirror.redact(error),file=__import__("sys").stderr)
        raise SystemExit(1)
