Option Explicit
Dim shell, fso, folder, python
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
python = folder & "\moteur-local\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(python) Then
  MsgBox "Le moteur Polyglot n est pas installe dans ce dossier. Lancez INSTALLER_POLYGLOT.vbs.", vbExclamation, "Polyglot"
  WScript.Quit
End If
shell.Run Chr(34) & python & Chr(34) & " " & Chr(34) & folder & "\video-locale\installer_video.py" & Chr(34), 0, False
