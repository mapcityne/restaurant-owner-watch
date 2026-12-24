import json, os, re, time, urllib.parse, urllib.request, http.cookiejar
K = {k: bool(os.environ.get(k)) for k in ("DATA_GO_KR_KEY", "VWORLD_KEY", "REB_KEY")}
print(K)
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
op.addheaders = [("User-Agent", "Mozilla/5.0")]
try:
    t = op.open("https://www.data.go.kr/data/15004246/fileData.do", timeout=30).read().decode("utf-8", "replace")
    print(len(t))
    for w in ("fileDownload", "atchFileId", "fn_fileDataDown", "contentUrl", "odcloud", "uddi"):
        for m in list(re.finditer(w, t))[:4]:
            print(w, "|", re.sub(r"\s+", " ", t[max(0, m.start() - 120):m.start() + 220]))
except Exception as ex:
    print(type(ex).__name__, ex)
try:
    j = op.open("https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?recommendDataYn=Y&publicDataPk=15004246&publicDataDetailPk=", timeout=30).read().decode("utf-8", "replace")
    print(j[:1500])
except Exception as ex:
    print(type(ex).__name__, ex)
