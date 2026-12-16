' Fabrique distribution\Installer GUELAGLOU.exe (version pour les testeurs, sans vos fichiers personnels).
Option Explicit
Dim shell, fso, folder, python, result
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
python = folder & "\moteur-local\.venv\Scripts\python.exe"
If Not fso.FileExists(python) Then
  MsgBox "Le moteur GUELAGLOU n'est pas installé dans ce dossier.", vbExclamation, "GUELAGLOU"
  WScript.Quit
End If
result = shell.Run("cmd /c """"" & python & """ """ & folder & "\installation\construire_installateur.py"" > """ & folder & "\distribution-construction.log"" 2>&1""", 0, True)
If result = 0 And fso.FileExists(folder & "\distribution\Installer GUELAGLOU.exe") Then
  MsgBox "Installateur créé :" & vbCrLf & folder & "\distribution\Installer GUELAGLOU.exe" & vbCrLf & vbCrLf & _
         "C'est ce fichier qu'il faut envoyer aux testeurs (avec leur code d'accès, séparément).", vbInformation, "GUELAGLOU"
  shell.Run "explorer.exe /select,""" & folder & "\distribution\Installer GUELAGLOU.exe""", 1, False
Else
  MsgBox "La fabrication a échoué. Détails : distribution-construction.log", vbExclamation, "GUELAGLOU"
End If
