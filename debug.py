import requests,re,urllib.parse
B="https://ceice.gva.es"; F="/auto/Actas/126_AUDICIO_I_LLENGUATGE/AUDICIO_I_LLENGUATGE_-_A2/"
P=B+"/es/web/rrhh-educacion/actas-de-tribunales-de-oposiciones-docentes?viewUrl163373550="+F
s=requests.Session(); s.headers["User-Agent"]="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36"
for u in [B+F, P, B+F+"ActaFinalFaseOposicio.pdf", B+F+"index.html"]:
    try: r=s.get(u,timeout=30)
    except Exception as e: print("ERR",u,e); continue
    print("=====",u,r.status_code,r.headers.get("Content-Type"),len(r.content))
    if "html" in r.headers.get("Content-Type",""):
        t=urllib.parse.unquote(r.text)
        for m in sorted(set(re.findall(r'[^"\'\s<>]*(?:Actas|auto/)[^"\'\s<>]*',t)))[:60]: print("  ref:",m)
        for m in re.findall(r'<iframe[^>]*>',t)[:5]: print("  iframe:",m)
        i=t.find("163373550"); print("  ctx:",t[max(0,i-300):i+1500].replace("\n"," ") if i>=0 else "no portlet id")
