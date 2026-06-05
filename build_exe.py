"""
CampusSync — Build Portable Setup
===================================
Creates a fully self-contained portable distribution of CampusSync
that works on ANY Windows PC without requiring Python or Node.js.

What it produces:
  build/CampusSync/           — Portable app folder (can be zipped and shared)
  build/CampusSync_Setup.exe  — Inno Setup installer (if Inno Setup is installed)

How it works:
  1. Builds the React frontend (npm run build)
  2. Downloads Python Embeddable (portable Python, ~15MB)
  3. Installs pip + backend dependencies into the embedded Python
  4. Copies backend code + compiled frontend into the portable folder
  5. Creates a launcher batch script (CampusSync.bat)
  6. Generates and compiles an Inno Setup installer script

Usage:
  python build_exe.py
"""

import subprocess
import shutil
import sys
import os
import urllib.request
import zipfile

# ── Configuration ──
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
BUILD_DIR = os.path.join(ROOT_DIR, "build")
APP_DIR = os.path.join(BUILD_DIR, "CampusSync")
PYTHON_DIR = os.path.join(APP_DIR, "python")

# Python embeddable download URL (3.10.11 — stable, matches your 3.10.x)
PYTHON_EMBED_URL = "https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip"
PYTHON_EMBED_ZIP = os.path.join(BUILD_DIR, "python-embed.zip")

# Get pip script
GET_PIP_URL = "https://bootstrap.pypa.io/get-pip.py"
GET_PIP_PATH = os.path.join(BUILD_DIR, "get-pip.py")


def run(cmd, cwd=None, shell=True, check=True):
    """Run a command and exit on failure."""
    print(f"\n  > {cmd}")
    result = subprocess.run(cmd, cwd=cwd, shell=shell)
    if check and result.returncode != 0:
        print(f"\n[ERROR] Command failed with exit code {result.returncode}")
        sys.exit(result.returncode)
    return result


def download(url, dest):
    """Download a file with progress indication."""
    if os.path.exists(dest):
        print(f"  [CACHED] {os.path.basename(dest)}")
        return
    print(f"  Downloading {os.path.basename(dest)}...")
    urllib.request.urlretrieve(url, dest)
    print(f"  Downloaded: {os.path.getsize(dest) / 1024 / 1024:.1f} MB")


def main():
    print("=" * 60)
    print("  CampusSync — Build Portable Setup")
    print("=" * 60)

    # ── Clean previous build ──
    if os.path.exists(APP_DIR):
        print("\n[CLEAN] Removing previous build...")
        shutil.rmtree(APP_DIR)
    os.makedirs(BUILD_DIR, exist_ok=True)
    os.makedirs(APP_DIR, exist_ok=True)

    # ═══════════════════════════════════════════════
    # STEP 1: Build the React frontend
    # ═══════════════════════════════════════════════
    print("\n" + "=" * 60)
    print("  STEP 1/5: Building React frontend")
    print("=" * 60)

    run("npm install", cwd=FRONTEND_DIR)
    run("npm run build", cwd=FRONTEND_DIR)

    frontend_dist = os.path.join(FRONTEND_DIR, "dist")
    if not os.path.exists(frontend_dist):
        print("[ERROR] Frontend build failed — dist/ not found!")
        sys.exit(1)

    # ═══════════════════════════════════════════════
    # STEP 2: Download Python Embeddable
    # ═══════════════════════════════════════════════
    print("\n" + "=" * 60)
    print("  STEP 2/5: Setting up Embedded Python")
    print("=" * 60)

    download(PYTHON_EMBED_URL, PYTHON_EMBED_ZIP)

    print("  Extracting Python embeddable...")
    with zipfile.ZipFile(PYTHON_EMBED_ZIP, 'r') as zf:
        zf.extractall(PYTHON_DIR)

    # Enable pip: Uncomment 'import site' in python310._pth
    pth_file = os.path.join(PYTHON_DIR, "python310._pth")
    if os.path.exists(pth_file):
        with open(pth_file, 'r') as f:
            content = f.read()
        content = content.replace("#import site", "import site")
        # Also add Lib\site-packages so pip-installed packages are found
        if "Lib\\site-packages" not in content:
            content += "\nLib\\site-packages\n"
        with open(pth_file, 'w') as f:
            f.write(content)
        print("  Enabled 'import site' in python310._pth")

    # Install pip
    download(GET_PIP_URL, GET_PIP_PATH)
    python_exe = os.path.join(PYTHON_DIR, "python.exe")
    print("  Installing pip...")
    run(f'"{python_exe}" "{GET_PIP_PATH}" --no-warn-script-location', check=True)

    # ═══════════════════════════════════════════════
    # STEP 3: Install backend dependencies
    # ═══════════════════════════════════════════════
    print("\n" + "=" * 60)
    print("  STEP 3/5: Installing backend dependencies")
    print("=" * 60)

    pip_exe = os.path.join(PYTHON_DIR, "Scripts", "pip.exe")
    deps = ["fastapi", "uvicorn[standard]", "sqlalchemy", "aiosqlite", "pydantic", "openpyxl"]
    deps_str = " ".join(f'"{d}"' for d in deps)
    run(f'"{pip_exe}" install {deps_str} --no-warn-script-location', check=True)

    # ═══════════════════════════════════════════════
    # STEP 4: Copy application files
    # ═══════════════════════════════════════════════
    print("\n" + "=" * 60)
    print("  STEP 4/5: Copying application files")
    print("=" * 60)

    app_backend = os.path.join(APP_DIR, "app")
    os.makedirs(app_backend, exist_ok=True)

    # Copy backend Python files
    backend_files = ["main.py", "models.py", "schemas.py", "database.py"]
    for f in backend_files:
        src = os.path.join(BACKEND_DIR, f)
        dst = os.path.join(app_backend, f)
        shutil.copy2(src, dst)
        print(f"  Copied {f}")

    # Copy compiled frontend dist/
    app_dist = os.path.join(app_backend, "dist")
    shutil.copytree(frontend_dist, app_dist)
    print("  Copied frontend dist/")

    # ═══════════════════════════════════════════════
    # STEP 5: Create launcher scripts
    # ═══════════════════════════════════════════════
    print("\n" + "=" * 60)
    print("  STEP 5/5: Creating launcher")
    print("=" * 60)

    # Main launcher — CampusSync.bat
    launcher_path = os.path.join(APP_DIR, "CampusSync.bat")
    with open(launcher_path, 'w') as f:
        f.write('@echo off\r\n')
        f.write('title CampusSync - Timetable Management System\r\n')
        f.write('echo.\r\n')
        f.write('echo ==================================================\r\n')
        f.write('echo   CampusSync - Timetable Management System\r\n')
        f.write('echo ==================================================\r\n')
        f.write('echo.\r\n')
        f.write('echo Starting server...\r\n')
        f.write('echo.\r\n')
        f.write('REM Stop any stale processes running on port 8000\r\n')
        f.write('for /f "tokens=5" %%a in (\'netstat -aon ^| findstr :8000 ^| findstr LISTENING\') do taskkill /f /pid %%a >nul 2>nul\r\n')
        f.write('echo The application will open in your browser shortly.\r\n')
        f.write('echo.\r\n')
        f.write('echo DO NOT CLOSE THIS WINDOW while using the app.\r\n')
        f.write('echo Press Ctrl+C to stop the server.\r\n')
        f.write('echo.\r\n')
        f.write('\r\n')
        f.write('cd /d "%~dp0"\r\n')
        f.write('\r\n')
        f.write('REM Start browser after a delay\r\n')
        f.write('start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8000"\r\n')
        f.write('\r\n')
        f.write('REM Start the FastAPI server\r\n')
        f.write('python\\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --app-dir app\r\n')
    print(f"  Created CampusSync.bat")

    # Desktop shortcut helper — creates a .vbs launcher for cleaner execution
    vbs_path = os.path.join(APP_DIR, "CampusSync.vbs")
    with open(vbs_path, 'w') as f:
        f.write('Set WshShell = CreateObject("WScript.Shell")\r\n')
        f.write('WshShell.CurrentDirectory = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)\r\n')
        f.write('WshShell.Run "CampusSync.bat", 1, False\r\n')
    print(f"  Created CampusSync.vbs")

    # ═══════════════════════════════════════════════
    # DONE — Summary
    # ═══════════════════════════════════════════════
    total_size = sum(
        os.path.getsize(os.path.join(dp, f))
        for dp, dn, filenames in os.walk(APP_DIR)
        for f in filenames
    )

    print("\n" + "=" * 60)
    print("  BUILD COMPLETE!")
    print("=" * 60)
    print(f"\n  Portable app: {APP_DIR}")
    print(f"  Total size:   {total_size / 1024 / 1024:.1f} MB")
    print(f"\n  To run: Double-click CampusSync.bat in the app folder")
    print(f"  To share: Zip the '{APP_DIR}' folder and send it\n")

    # ═══════════════════════════════════════════════
    # BONUS: Generate Inno Setup script
    # ═══════════════════════════════════════════════
    iss_path = os.path.join(BUILD_DIR, "CampusSync_Setup.iss")
    with open(iss_path, 'w') as f:
        f.write('; CampusSync Inno Setup Script\r\n')
        f.write('; Auto-generated by build_exe.py\r\n')
        f.write('\r\n')
        f.write('[Setup]\r\n')
        f.write('AppName=CampusSync\r\n')
        f.write('AppVersion=1.0\r\n')
        f.write('AppPublisher=CampusSync Team\r\n')
        f.write('DefaultDirName={autopf}\\CampusSync\r\n')
        f.write('DefaultGroupName=CampusSync\r\n')
        f.write('OutputDir=.\r\n')
        f.write('OutputBaseFilename=CampusSync_Setup\r\n')
        f.write('Compression=lzma2/ultra64\r\n')
        f.write('SolidCompression=yes\r\n')
        f.write('PrivilegesRequired=lowest\r\n')
        f.write('PrivilegesRequiredOverridesAllowed=dialog\r\n')
        f.write('WizardStyle=modern\r\n')
        f.write('SetupIconFile=\r\n')
        f.write('UninstallDisplayIcon={app}\\CampusSync.bat\r\n')
        f.write('\r\n')
        f.write('[Files]\r\n')
        f.write(f'Source: "CampusSync\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs\r\n')
        f.write('\r\n')
        f.write('[Icons]\r\n')
        f.write('Name: "{group}\\CampusSync"; Filename: "{app}\\CampusSync.bat"; WorkingDir: "{app}"\r\n')
        f.write('Name: "{autodesktop}\\CampusSync"; Filename: "wscript.exe"; Parameters: """{app}\\CampusSync.vbs"""; WorkingDir: "{app}"; Tasks: desktopicon\r\n')
        f.write('Name: "{group}\\Uninstall CampusSync"; Filename: "{uninstallexe}"\r\n')
        f.write('\r\n')
        f.write('[Tasks]\r\n')
        f.write('Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"\r\n')
        f.write('\r\n')
        f.write('[Run]\r\n')
        f.write('Filename: "wscript.exe"; Parameters: """{app}\\CampusSync.vbs"""; WorkingDir: "{app}"; Description: "Launch CampusSync"; Flags: nowait postinstall skipifsilent\r\n')

    print(f"  Inno Setup script: {iss_path}")

    # Try to compile with Inno Setup if available
    iscc_paths = [
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
        r"C:\Program Files (x86)\Inno Setup 5\ISCC.exe",
    ]
    iscc_exe = None
    for p in iscc_paths:
        if os.path.exists(p):
            iscc_exe = p
            break

    if iscc_exe:
        print(f"\n  Compiling installer with Inno Setup...")
        result = run(f'"{iscc_exe}" "{iss_path}"', check=False)
        if result.returncode == 0:
            setup_exe = os.path.join(BUILD_DIR, "CampusSync_Setup.exe")
            print(f"\n  [OK] INSTALLER READY: {setup_exe}")
        else:
            print("\n  [WARNING] Inno Setup compilation failed — use the portable folder instead")
    else:
        print("\n  [INFO] Inno Setup not found — to create an installer:")
        print("    1. Install Inno Setup from https://jrsoftware.org/isdownload.php")
        print(f"    2. Open '{iss_path}' in Inno Setup and compile")
        print(f"\n  Or just zip the '{APP_DIR}' folder to share it!")


if __name__ == "__main__":
    main()
