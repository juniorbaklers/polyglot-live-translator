Option Explicit
Dim shell, fso, folder, python, args
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
python = folder & "\moteur-local\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(python) Then
  MsgBox "Le moteur Polyglot n est pas installe dans ce dossier. Lancez INSTALLER_POLYGLOT.vbs.", vbExclamation, "Polyglot"
  WScript.Quit
End If
args = ""
If WScript.Arguments.Count > 0 Then args = " " & Chr(34) & WScript.Arguments(0) & Chr(34)
shell.CurrentDirectory = folder & "\moteur-local"
shell.Run Chr(34) & python & Chr(34) & " " & Chr(34) & folder & "\polyglot_video.py" & Chr(34) & args, 1, False
