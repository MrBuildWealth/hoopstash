#!/usr/bin/env python3
"""Put Hoopstash on this computer as a program, with its own icon and its own window.
A contribution to the community by MrBuildWealth, https://mrbuildwealth.com

Mac: builds Hoopstash in your Applications folder. Windows: makes a Desktop and Start menu shortcut.
Run it again after downloading a newer copy. Your fonts, designs and saved files are not touched.
"""
import os, sys, shutil, subprocess, plistlib

if sys.version_info < (3, 8):
    sys.exit('Hoopstash needs Python 3.8 or newer. Get it from https://www.python.org/downloads/')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import makename as m   # noqa: E402

PROGRAM = os.path.join(m.MINE, 'program')
QUIET = bool(os.environ.get('HOOPSTASH_QUIET'))
BROWSER = 'You can still use it in your web browser: double-click Start Hoopstash.'


def mac():
    swiftc = shutil.which('swiftc')
    if not swiftc:
        sys.exit('The Mac is missing Apple\'s free developer tools. In Terminal run:  xcode-select --install\n' + BROWSER)
    app = os.path.join(os.path.expanduser('~'), 'Applications', 'Hoopstash.app')
    inside = os.path.join(app, 'Contents')
    os.makedirs(os.path.join(inside, 'MacOS'), exist_ok=True)
    os.makedirs(os.path.join(inside, 'Resources'), exist_ok=True)
    print('Building the program. This takes about a minute.', flush=True)
    built = subprocess.run([swiftc, '-O', os.path.join(HERE, 'window.swift'), '-o', os.path.join(inside, 'MacOS', 'Hoopstash')])
    if built.returncode:
        sys.exit('The Mac could not build the program. If a box offered to install developer tools, accept it, then run this again.\n' + BROWSER)
    shutil.copyfile(os.path.join(HERE, 'icon.icns'), os.path.join(inside, 'Resources', 'icon.icns'))
    why = 'Hoopstash reads the embroidery fonts and designs in the folder you pick, and saves your files.'
    with open(os.path.join(inside, 'Info.plist'), 'wb') as fh:
        plistlib.dump({'CFBundleName': 'Hoopstash', 'CFBundleIdentifier': 'io.github.hoopstash', 'CFBundleExecutable': 'Hoopstash',
                       'CFBundlePackageType': 'APPL', 'CFBundleShortVersionString': '1.0', 'CFBundleIconFile': 'icon',
                       'NSHighResolutionCapable': True, 'NSAppTransportSecurity': {'NSAllowsLocalNetworking': True},
                       'NSDocumentsFolderUsageDescription': why, 'NSDownloadsFolderUsageDescription': why,
                       'NSDesktopFolderUsageDescription': why,
                       'HoopstashPython': sys.executable, 'HoopstashScript': os.path.join(PROGRAM, 'start.py')}, fh)
    subprocess.run(['/usr/bin/codesign', '--force', '-s', '-', app], check=False)
    print('\nDone. Hoopstash is in your Applications folder (the one inside your home folder).')
    print('Keep it in the Dock: right-click its icon there, Options, Keep in Dock.')
    if not QUIET:
        subprocess.run(['/usr/bin/open', app], check=False)


SHORTCUTS = r'''
$shell = New-Object -ComObject WScript.Shell
foreach ($place in 'Desktop', 'Programs') {
  $link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath($place)) 'Hoopstash.lnk'))
  $link.TargetPath = $env:HS_PYTHON
  $link.Arguments = '"' + $env:HS_SCRIPT + '" --window'
  $link.WorkingDirectory = Split-Path $env:HS_SCRIPT
  $link.IconLocation = $env:HS_ICON
  $link.Save()
}
'''


def windows():
    quiet_python = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    if not os.path.exists(quiet_python):
        quiet_python = sys.executable
    env = dict(os.environ, HS_PYTHON=quiet_python, HS_SCRIPT=os.path.join(PROGRAM, 'start.py'), HS_ICON=os.path.join(PROGRAM, 'icon.ico'))
    made = subprocess.run(['powershell', '-NoProfile', '-Command', SHORTCUTS], env=env)
    if made.returncode:
        sys.exit('Windows did not make the shortcut.\n' + BROWSER)
    print('\nDone. Hoopstash is on your Desktop and in the Start menu.')
    if not QUIET:
        subprocess.Popen([quiet_python, env['HS_SCRIPT'], '--window'], cwd=PROGRAM)


def main():
    if os.name != 'nt' and sys.platform != 'darwin':
        sys.exit(BROWSER)
    os.makedirs(PROGRAM, exist_ok=True)
    if os.path.realpath(HERE) != os.path.realpath(PROGRAM):   # its own copy, so the download can be thrown away
        shutil.copytree(HERE, PROGRAM, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
    windows() if os.name == 'nt' else mac()


if __name__ == '__main__':
    main()
