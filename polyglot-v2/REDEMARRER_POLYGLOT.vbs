Option Explicit
Dim shell, files, folder, python, command, answer
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
folder = files.GetParentFolderName(WScript.ScriptFullName)
answer = MsgBox("Arretez la traduction et exportez votre transcription avant de continuer. Redemarrer le moteur de ce dossier ?", vbYesNo + vbQuestion, "Polyglot")
If answer <> vbYes Then WScript.Quit 0
python = "py -3.11"
On Error Resume Next
If files.FileExists(folder & "\moteur-local\.venv-leger\Scripts\python.exe") Then
  command = Chr(34) & folder & "\moteur-local\.venv-leger\Scripts\python.exe" & Chr(34)
  answer = shell.Run(command & " --version", 0, True)
  If Err.Number = 0 And answer = 0 Then python = command
  Err.Clear
End If
If python = "py -3.11" And files.FileExists(folder & "\moteur-local\.venv\Scripts\python.exe") Then
  command = Chr(34) & folder & "\moteur-local\.venv\Scripts\python.exe" & Chr(34)
  answer = shell.Run(command & " --version", 0, True)
  If Err.Number = 0 And answer = 0 Then python = command
  Err.Clear
End If
On Error GoTo 0
command = python & " " & Chr(34) & folder & "\moteur-local\runtime_tools.py" & Chr(34) & " restart"
On Error Resume Next
answer = shell.Run(command, 0, True)
If Err.Number <> 0 Then
  MsgBox "Demarrage impossible. Ouvrez INSTALLER_POLYGLOT.vbs pour reparer Python dans ce dossier.", vbExclamation, "Polyglot"
End If
