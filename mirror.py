"""Mirrors AppsFlyer's Unity package into this repo's releases, for the RiseOn UPM registry.

AppsFlyer's UPM package is the head of its upm branch, rewritten at each release, and the tree of each release tag
"v<version>" (release candidates and the Strict builds left out). Every version found there is mirrored: a release named
after the version, holding "appsflyer-unity-plugin-<version>.tgz". A version already released here is never uploaded
again.

    python mirror.py      # needs GH_TOKEN and GITHUB_REPOSITORY, as the workflow sets them
"""
import io, json, os, re, subprocess, tarfile, tempfile, urllib.error, urllib.request

SOURCE = "AppsFlyerSDK/appsflyer-unity-plugin"
BRANCH = "upm"


def fetch(url, api=False):
    headers = {"User-Agent": "riseon-appsflyer-mirror"}
    if api:
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=600) as response:
        return response.read()


def refs():
    """The upm branch's head, then every release tag."""
    found, page = [f"refs/heads/{BRANCH}"], 1
    while True:
        url = f"https://api.github.com/repos/{SOURCE}/tags?per_page=100&page={page}"
        batch = json.loads(fetch(url, api=True))
        if not batch:
            return found
        found += [f"refs/tags/{each['name']}" for each in batch if re.fullmatch(r"v\d+\.\d+\.\d+", each["name"])]
        page += 1


def gh(*args, check=True):
    return subprocess.run(["gh", *args, "-R", os.environ["GITHUB_REPOSITORY"]], check=check, capture_output=True, text=True)


def repack(archive):
    """GitHub's archive keeps the branch under "<repo>-<branch>/"; an npm tarball keeps the package under "package/"."""
    out = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(archive)) as source, tarfile.open(fileobj=out, mode="w:gz") as target:
        for member in source.getmembers():
            parts = member.name.split("/", 1)
            if len(parts) < 2 or not parts[1] or member.type in (tarfile.XGLTYPE, tarfile.XHDTYPE):
                continue
            content = source.extractfile(member) if member.isfile() else None
            member.name = "package/" + parts[1]
            target.addfile(member, content)
    return out.getvalue()


def main():
    seen = set()
    for ref in refs():
        try:
            manifest = json.loads(fetch(f"https://raw.githubusercontent.com/{SOURCE}/{ref}/package.json"))
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            print(f"{ref}: no package.json, not a UPM package")
            continue
        version = manifest["version"]
        if manifest.get("name") != "appsflyer-unity-plugin" or version in seen:
            continue
        seen.add(version)
        asset = f"{manifest['name']}-{version}.tgz"
        view = gh("release", "view", version, "--json", "assets", check=False)
        if view.returncode == 0 and any(each["name"] == asset for each in json.loads(view.stdout)["assets"]):
            continue

        with tempfile.TemporaryDirectory() as temp:
            path = os.path.join(temp, asset)
            with open(path, "wb") as file:
                file.write(repack(fetch(f"https://codeload.github.com/{SOURCE}/tar.gz/{ref}")))
            if view.returncode != 0:
                gh("release", "create", version, path, "--title", f"AppsFlyer {version}",
                   "--notes", f"AppsFlyer's Unity package, as {ref.split('/', 2)[2]} held it.")
            else:
                # A run that failed after creating the release left it without its file.
                gh("release", "upload", version, path, "--clobber")
        print("mirrored", asset, flush=True)


if __name__ == "__main__":
    main()