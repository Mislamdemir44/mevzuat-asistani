import uvicorn

if __name__ == "__main__":
    print("Mevzuat Asistanı: http://localhost:8010 (ilk açılışta veriler indirilir)")
    uvicorn.run("mevzuat.sunucu:app", host="127.0.0.1", port=8010)
