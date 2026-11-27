"""Mirrors AppsFlyer's Unity package into this repo's releases, for the RiseOn UPM registry.

AppsFlyer publishes its UPM package only as the head of its upm branch, rewritten at each release, so each new version
there is mirrored as it appears: a release named after the version, holding "appsflyer-unity-plugin-<version>.tgz".
A version already released here is never uploaded again.

    python mirror.py      # needs GH_TOKEN and GITHUB_REPOSITORY, as the workflow sets them
"""
import io, json, os, subprocess, tarfile, tempfile, urllib.request

SOURCE = "AppsFlyerSDK/appsflyer-unity-plugin"
BRANCH = "upm"


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "riseon-appsflyer-mirror"}), timeout=600) as response:
        return response.read()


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
    manifest = json.loads(fetch(f"https://raw.githubusercontent.com/{SOURCE}/{BRANCH}/package.json"))
    version = manifest["version"]
    asset = f"{manifest['name']}-{version}.tgz"
    view = gh("release", "view", version, "--json", "assets", check=False)
    if view.returncode == 0 and any(each["name"] == asset for each in json.loads(view.stdout)["assets"]):
        return

    with tempfile.TemporaryDirectory() as temp:
        path = os.path.join(temp, asset)
        with open(path, "wb") as file:
            file.write(repack(fetch(f"https://codeload.github.com/{SOURCE}/tar.gz/refs/heads/{BRANCH}")))
        if view.returncode != 0:
            gh("release", "create", version, path, "--title", f"AppsFlyer {version}",
               "--notes", "AppsFlyer's Unity package, as the head of its upm branch held it.")
        else:
            # A run that failed after creating the release left it without its file.
            gh("release", "upload", version, path, "--clobber")
    print("mirrored", asset)


if __name__ == "__main__":
    main()