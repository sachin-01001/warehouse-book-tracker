@echo off
rem Right-click -> Run as administrator (ek hi baar)
netsh advfirewall firewall add rule name="Warehouse 8000" dir=in action=allow protocol=TCP localport=8000 profile=private,domain remoteip=localsubnet
echo Dusre computer par kholein:  http://IS-PC-KA-IPv4:8000
ipconfig | findstr IPv4
pause
