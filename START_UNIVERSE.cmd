@echo off
setlocal
pushd "%~dp0" || exit /b 1
rem Prefer the existing installation, then the official Windows Python launcher.
if exist "runtime\pythonw.exe" (
  "runtime\python.exe" -I -c "import tkinter, sqlite3" >nul 2>&1
  if not errorlevel 1 (
    start "" "runtime\pythonw.exe" -I -X utf8 "scripts\desktop.py"
    goto done
  )
)
if exist ".venv\Scripts\pythonw.exe" (
  ".venv\Scripts\python.exe" -I -c "import sys,tkinter;assert sys.version_info[:2] in [(3,11),(3,12)] and sys.maxsize>2**32" >nul 2>&1
  if not errorlevel 1 (
    start "" ".venv\Scripts\pythonw.exe" -I -X utf8 "scripts\desktop.py"
    goto done
  )
)
for %%V in (311 312) do (
  if exist "%LocalAppData%\Programs\Python\Python%%V\pythonw.exe" (
    "%LocalAppData%\Programs\Python\Python%%V\python.exe" -I -c "import tkinter,sys;assert sys.maxsize>2**32" >nul 2>&1
    if not errorlevel 1 (
      start "" "%LocalAppData%\Programs\Python\Python%%V\pythonw.exe" -I -X utf8 "scripts\desktop.py"
      goto done
    )
  )
)
for %%V in (3.11 3.12) do (
  py -%%V -I -c "import tkinter,sys;assert sys.maxsize>2**32" >nul 2>&1
  if not errorlevel 1 (
    start "" pyw -%%V -I -X utf8 "scripts\desktop.py"
    goto done
  )
)
rem Use a graphical prompt when Python is missing. Never change script policy.
where winget.exe >nul 2>&1
if not errorlevel 1 (
  powershell.exe -NoProfile -STA -Command "Add-Type -AssemblyName PresentationFramework; if ([System.Windows.MessageBox]::Show('UNI-VERSE needs 64-bit Python. Install Python 3.11 for this user using Windows Package Manager? Keep the Python launcher and Tcl/Tk options selected.','UNI-VERSE setup','YesNo','Information') -ne 'Yes') { exit 1 }"
  if errorlevel 1 goto done
  winget install --id Python.Python.3.11 --exact --source winget --scope user --interactive
  if exist "%LocalAppData%\Programs\Python\Python311\pythonw.exe" (
    start "" "%LocalAppData%\Programs\Python\Python311\pythonw.exe" -I -X utf8 "scripts\desktop.py"
    goto done
  )
)
powershell.exe -NoProfile -STA -Command "Add-Type -AssemblyName PresentationFramework; if ([System.Windows.MessageBox]::Show('UNI-VERSE needs Python 3.11 or 3.12 (64-bit) with the Python launcher and Tcl/Tk. Open the official installer page? After installation, double-click START_UNIVERSE again.', 'UNI-VERSE setup','YesNo','Information') -eq 'Yes') { Start-Process 'https://www.python.org/downloads/windows/' }"
:done
popd
