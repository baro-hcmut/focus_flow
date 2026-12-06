Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
rootDir = fso.GetParentFolderName(scriptDir)
mainPy = fso.BuildPath(rootDir, "main.py")

If Not fso.FileExists(mainPy) Then
    MsgBox "Khong tim thay file main.py tai: " & mainPy, vbCritical, "Focus Flow"
    WScript.Quit 1
End If

WshShell.CurrentDirectory = rootDir

Function CommandExists(cmdName)
    On Error Resume Next
    Dim rc
    rc = WshShell.Run("cmd /c where " & cmdName & " >nul 2>&1", 0, True)
    If Err.Number <> 0 Then
        CommandExists = False
        Err.Clear
    Else
        CommandExists = (rc = 0)
    End If
    On Error GoTo 0
End Function

Dim pyExe
pyExe = ""

Dim venvPyw1, venvPyw2
venvPyw1 = fso.BuildPath(rootDir, ".venv\Scripts\pythonw.exe")
venvPyw2 = fso.BuildPath(rootDir, "venv\Scripts\pythonw.exe")

If fso.FileExists(venvPyw1) Then
    pyExe = """" & venvPyw1 & """"
ElseIf fso.FileExists(venvPyw2) Then
    pyExe = """" & venvPyw2 & """"
ElseIf CommandExists("pythonw") Then
    pyExe = "pythonw"
ElseIf CommandExists("pyw") Then
    pyExe = "pyw"
ElseIf CommandExists("python") Then
    pyExe = "python"
ElseIf CommandExists("py") Then
    pyExe = "py"
Else
    MsgBox "Khong tim thay Python (pythonw/pyw) trong PATH.", vbCritical, "Focus Flow"
    WScript.Quit 1
End If

WshShell.Run pyExe & " """ & mainPy & """", 0, False
