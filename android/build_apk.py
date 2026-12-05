"""Build MeenVazhi.apk with the Android SDK command-line tools (no Gradle, no Android Studio).

Needs: JDK 17 (JAVA_HOME), an SDK with build-tools and a platform (ANDROID_SDK_ROOT), and the static
export made by `python tools/export_static.py`.

The signing key is created on first use next to the SDK, outside the repository. Keep it: Android
only accepts an update that is signed with the same key.

Run: python android/build_apk.py
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = ROOT / "build" / "apk-site"
WORK = ROOT / "build" / "apk"
SDK = Path(os.environ.get("ANDROID_SDK_ROOT", ROOT.parent / "android-sdk" / "sdk"))
JAVA = Path(os.environ.get("JAVA_HOME", r"C:\Program Files\Microsoft\jdk-17.0.21.103-hotspot"))
SIGNING = SDK.parent / "signing"
OUTPUT = ROOT.parent / "APK" / "MeenVazhi.apk"
RUNTIME = SDK.parent / "libs" / "ort.aar"  # com.microsoft.onnxruntime:onnxruntime-android 1.32.0
ABIS = ("arm64-v8a", "armeabi-v7a")


def newest(folder: Path) -> Path:
    found = sorted(p for p in folder.iterdir() if p.is_dir())
    if not found:
        raise SystemExit(f"nothing installed in {folder}")
    return found[-1]


def run(*cmd) -> None:
    env = os.environ | {"JAVA_HOME": str(JAVA), "PATH": f"{JAVA / 'bin'}{os.pathsep}{os.environ['PATH']}"}
    r = subprocess.run([str(c) for c in cmd], env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"{Path(str(cmd[0])).name} failed:\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")


def add_model(folder: Path) -> None:
    """The photo-ID model published by `python -m ml.publish`, carried inside the app."""
    folder.mkdir(parents=True)
    model, labels = ROOT / "models" / "fishid.onnx", ROOT / "models" / "fishid_labels.json"
    if not model.exists() or not labels.exists():
        raise SystemExit("no model in models/: run `python -m ml.publish` first")
    shutil.copy2(model, folder / "fishid.onnx")
    data = json.loads(labels.read_text(encoding="utf-8"))
    metrics = json.loads((ROOT / "ml" / "results" / "metrics.json").read_text(encoding="utf-8"))
    data["single_view_threshold"] = metrics["answer_threshold"]  # measured on validation, one view
    (folder / "labels.json").write_text(json.dumps(data), encoding="utf-8")


def unpack_runtime(folder: Path) -> Path:
    if not RUNTIME.exists():
        raise SystemExit(f"missing {RUNTIME}: download onnxruntime-android from Maven Central")
    with zipfile.ZipFile(RUNTIME) as z:
        z.extractall(folder)
    return folder


def signing_key() -> tuple[Path, Path]:
    SIGNING.mkdir(parents=True, exist_ok=True)
    key, password = SIGNING / "meenvazhi.keystore", SIGNING / "password.txt"
    if not key.exists():
        password.write_text(secrets.token_urlsafe(24), encoding="ascii")
        run(JAVA / "bin" / "keytool.exe", "-genkeypair", "-keystore", key, "-storepass:file", password,
            "-keypass:file", password, "-alias", "meenvazhi", "-keyalg", "RSA", "-keysize", "2048",
            "-validity", "10000", "-dname", "CN=MeenVazhi")
        print(f"created a new signing key in {SIGNING} - back it up")
    return key, password


def main() -> None:
    if not (SITE / "ta" / "index.html").exists():
        raise SystemExit("run `python tools/export_static.py` first")
    tools = newest(SDK / "build-tools")
    android_jar = newest(SDK / "platforms") / "android.jar"
    if WORK.exists():
        shutil.rmtree(WORK)
    for d in ("res/drawable", "classes", "dex", "assets"):
        (WORK / d).mkdir(parents=True)
    shutil.copytree(HERE / "res", WORK / "res", dirs_exist_ok=True)
    shutil.copy2(ROOT / "app" / "static" / "icons" / "icon-512.png", WORK / "res" / "drawable" / "icon.png")
    shutil.copytree(SITE, WORK / "assets" / "site")
    add_model(WORK / "assets" / "model")
    runtime = unpack_runtime(WORK / "ort")

    print("compiling resources and assets")
    run(tools / "aapt2.exe", "compile", "--dir", WORK / "res", "-o", WORK / "res.zip")
    run(tools / "aapt2.exe", "link", "-o", WORK / "base.apk", "-I", android_jar, "--manifest",
        HERE / "AndroidManifest.xml", "-A", WORK / "assets", "--java", WORK / "gen", WORK / "res.zip")

    print("compiling Java")
    sources = list((HERE / "src").rglob("*.java")) + list((WORK / "gen").rglob("*.java"))
    run(JAVA / "bin" / "javac.exe", "-encoding", "utf-8", "--release", "11", "-classpath",
        f"{android_jar}{os.pathsep}{runtime / 'classes.jar'}",
        "-d", WORK / "classes", *sources)
    run(tools / "d8.bat", "--release", "--min-api", "24", "--lib", android_jar, "--output", WORK / "dex",
        *(WORK / "classes").rglob("*.class"), runtime / "classes.jar")
    with zipfile.ZipFile(WORK / "base.apk", "a", zipfile.ZIP_DEFLATED) as z:
        for dex in sorted((WORK / "dex").glob("*.dex")):
            z.write(dex, dex.name)
        for abi in ABIS:  # native libraries of the ONNX runtime
            for lib in (runtime / "jni" / abi).glob("*.so"):
                z.write(lib, f"lib/{abi}/{lib.name}")

    print("aligning and signing")
    run(tools / "zipalign.exe", "-f", "-p", "4", WORK / "base.apk", WORK / "aligned.apk")
    key, password = signing_key()
    OUTPUT.parent.mkdir(exist_ok=True)
    run(tools / "apksigner.bat", "sign", "--ks", key, "--ks-pass", f"file:{password}", "--ks-key-alias", "meenvazhi",
        "--out", OUTPUT, WORK / "aligned.apk")
    run(tools / "apksigner.bat", "verify", OUTPUT)
    print(f"built {OUTPUT}  ({OUTPUT.stat().st_size / 1e6:.1f} MB), signature verified")


if __name__ == "__main__":
    main()
