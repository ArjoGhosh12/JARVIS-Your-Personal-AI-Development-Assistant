Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

folder = fso.GetParentFolderName(WScript.ScriptFullName)

shell.CurrentDirectory = folder
shell.Run "cmd.exe /c """ & folder & "\start_island.bat""", 0, False