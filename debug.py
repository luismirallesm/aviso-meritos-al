import requests
r=requests.get("https://ceice.gva.es/auto/Actas/126_AUDICIO_I_LLENGUATGE/AUDICIO_I_LLENGUATGE_-_A2/",timeout=30,headers={"User-Agent":"Mozilla/5.0 Chrome/131"})
print("BEGIN"); print(r.text); print("END")
