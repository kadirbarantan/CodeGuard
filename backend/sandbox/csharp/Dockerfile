# CodeGuard C# sandbox imajı (K5). Python (sandbox/python) ve JS (sandbox/js) imajlarının karşılığı.
#
# Kurmak için (backend klasöründe):
#     docker build -t codeguard-sandbox-csharp:1 sandbox/csharp
#
# İmaj bir kalıptır: içinde yalnızca .NET SDK, test araçları (xUnit, coverlet) ve çalıştırıcı vardır. Kullanıcının
# kodu imaja girmez; her çalıştırmada bu imajdan geçici kapsayıcılar açılır (kurulum, derleme, test).
# Güvenlik kuralları (ağ kapalı, CPU/bellek/süre sınırı, salt okunur dosya sistemi) kapsayıcı başlatılırken
# app/motor/sandbox.py tarafından uygulanır.

# TABAN yalnızca bulut testinde değiştirilir; normalde resmi .NET SDK imajı kullanılır (10: uzun süreli destek).
ARG TABAN=mcr.microsoft.com/dotnet/sdk:10.0
FROM ${TABAN}

ENV DOTNET_CLI_TELEMETRY_OPTOUT=1 \
    DOTNET_NOLOGO=1 \
    DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1 \
    DOTNET_GENERATE_ASPNET_CERTIFICATE=false \
    DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1 \
    NUGET_XMLDOC_MODE=skip

# Çalıştırıcı (kapsayıcının içindeki betik). Dış paket kullanmaz.
COPY calistirici/ /tmp/calistirici/
RUN dotnet publish /tmp/calistirici/Calistirici.csproj -c Release -o /opt/codeguard/calistirici \
    && rm -rf /tmp/calistirici /root/.nuget /root/.local /tmp/NuGetScratch*

# Test araçları: şablon test projesi bir kez restore edilir, paketler /opt/codeguard/paketler'e iner.
# Sandbox'ta ağ kapalıyken bu klasör yedek paket klasörüdür (sürümler araclar/CodeGuard.Testler.csproj'da sabit).
COPY araclar/ /opt/codeguard/sablon/
RUN mv /opt/codeguard/sablon/kapsama.runsettings /opt/codeguard/ \
    && mkdir /tmp/sablon && cp /opt/codeguard/sablon/CodeGuard.Testler.csproj /tmp/sablon/ \
    && NUGET_PACKAGES=/opt/codeguard/paketler dotnet restore /tmp/sablon/CodeGuard.Testler.csproj \
    && rm -rf /tmp/sablon /root/.nuget /root/.local /tmp/NuGetScratch* \
    && chmod -R a+rX /opt/codeguard

# Bağlama noktaları. 1000 numaralı kullanıcı root değildir; yalnızca kendi klasörlerine yazabilir.
# /calisma ve /derleme Docker hacimleridir: ilk bağlanışta bu sahipliği alırlar.
RUN mkdir -p /kaynak /testler /calisma /derleme /cikti /home/sandbox \
    && chown -R 1000:1000 /calisma /derleme /cikti /home/sandbox

ENV HOME=/home/sandbox

USER 1000:1000
WORKDIR /calisma
ENTRYPOINT ["dotnet", "/opt/codeguard/calistirici/Calistirici.dll"]
CMD ["test"]
