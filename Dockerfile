FROM mcr.microsoft.com/windows/servercore:ltsc2022

SHELL ["powershell", "-Command", "$ErrorActionPreference = 'Stop';"]

# Install Python 3.11
RUN Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe' \
        -OutFile 'C:\python-installer.exe'; \
    Start-Process -FilePath 'C:\python-installer.exe' \
        -ArgumentList '/quiet InstallAllUsers=1 PrependPath=1 Include_pip=1' -Wait; \
    Remove-Item 'C:\python-installer.exe'

# Install SumatraPDF
RUN New-Item -ItemType Directory -Path 'C:\Program Files\SumatraPDF' -Force | Out-Null; \
    Invoke-WebRequest -Uri 'https://www.sumatrapdfreader.org/dl/rel/3.5.2/SumatraPDF-3.5.2-64.exe' \
        -OutFile 'C:\Program Files\SumatraPDF\SumatraPDF.exe'

WORKDIR C:/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py .

EXPOSE 8495

CMD ["python", "server.py", "8495"]
