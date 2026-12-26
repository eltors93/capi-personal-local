
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json, os, urllib.request, urllib.error, imaplib, email
from email.header import decode_header
BASE=os.path.dirname(os.path.abspath(__file__)); os.chdir(BASE)
MEM=os.path.join(BASE,"memoria","memoria.json")
CLAVE=os.path.join(BASE,"clave-nvidia.txt")
ARCHIVOS=os.path.join(BASE,"archivos")
GMAIL=os.path.join(BASE,"gmail.txt")
VERSION="2026.12.26.1"
ACTUALIZACION="https://raw.githubusercontent.com/eltors93/capi-personal-local/main/"
MODELOS=["nvidia/nemotron-3.5-lightning-30b-a3b","z-ai/glm-5.3-flash","nvidia/nemotron-3-ultra-550b-a55b"]
def cargar():
    try:
        with open(MEM,encoding="utf-8") as f: return json.load(f)
    except Exception: return {"notas":[],"proyectos":[]}
def guardar(d):
    os.makedirs(os.path.dirname(MEM),exist_ok=True)
    with open(MEM,"w",encoding="utf-8") as f: json.dump(d,f,ensure_ascii=False,indent=2)
def leer_clave():
    try:
        with open(CLAVE,encoding="utf-8") as f: return f.read().strip()
    except Exception: return ""
def listar_archivos():
    os.makedirs(ARCHIVOS,exist_ok=True)
    nombres=[]
    for raiz,dirs,archivos in os.walk(ARCHIVOS):
        for nombre in archivos:
            ruta=os.path.relpath(os.path.join(raiz,nombre),ARCHIVOS)
            nombres.append(ruta)
    return sorted(nombres)
def leer_archivo(nombre):
    os.makedirs(ARCHIVOS,exist_ok=True)
    ruta=os.path.normpath(os.path.join(ARCHIVOS,nombre))
    if not ruta.startswith(ARCHIVOS): return None
    if not os.path.isfile(ruta): return None
    if os.path.getsize(ruta)>200000: return "Ese archivo es muy grande para leerlo completo. Pon uno más pequeño o dime qué parte quieres."
    try:
        with open(ruta,encoding="utf-8",errors="ignore") as f: return f.read(12000)
    except Exception: return None
def leer_gmail_config():
    try:
        lineas=[x.strip() for x in open(GMAIL,encoding="utf-8").read().splitlines() if x.strip() and not x.strip().startswith("PEGA_")]
        if len(lineas)>=2: return lineas[0],lineas[1]
    except Exception: pass
    return "",""
def texto_correo(valor):
    if not valor: return ""
    partes=[]
    for texto,cod in decode_header(valor):
        partes.append(texto.decode(cod or "utf-8",errors="ignore") if isinstance(texto,bytes) else texto)
    return " ".join(partes)
def ultimos_correos(cantidad=5):
    correo,clave=leer_gmail_config()
    if not correo or not clave: return None
    try:
        caja=imaplib.IMAP4_SSL("imap.gmail.com")
        caja.login(correo,clave)
        caja.select("INBOX",readonly=True)
        estado,datos=caja.search(None,"ALL")
        ids=datos[0].split()[-cantidad:]
        correos=[]
        for ident in reversed(ids):
            estado,parte=caja.fetch(ident,"(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            mensaje=email.message_from_bytes(parte[0][1])
            correos.append("- De: "+texto_correo(mensaje.get("From"))+"\n  Asunto: "+texto_correo(mensaje.get("Subject"))+"\n  Fecha: "+texto_correo(mensaje.get("Date")))
        caja.logout()
        return correos
    except Exception:
        return []
def actualizar():
    try:
        nueva=urllib.request.urlopen(ACTUALIZACION+"version.txt",timeout=15).read().decode().strip()
        if nueva==VERSION: return "Ya estás en la versión más nueva: "+VERSION
        for nombre in ("servidor.py","index.html"):
            contenido=urllib.request.urlopen(ACTUALIZACION+nombre,timeout=20).read()
            destino=os.path.join(BASE,nombre)
            if os.path.exists(destino):
                with open(destino+".bak","wb") as f: f.write(open(destino,"rb").read())
            with open(destino,"wb") as f: f.write(contenido)
        return "Actualizada a la versión "+nueva+". Apaga con Ctrl + C y vuelve a ejecutar py servidor.py. No toqué tu clave NVIDIA, tu Gmail, tu memoria ni tus archivos."
    except Exception:
        return "No pude actualizar ahora. Revisa internet o inténtalo otra vez diciéndome: actualízate"
def preguntar_nvidia(mensaje,datos):
    clave=leer_clave()
    if not clave or clave.startswith("PEGA_AQUI"): return None,"falta clave NVIDIA en tu PC"
    memoria="\n".join("- "+x for x in datos.get("notas",[])[-8:])
    ultimo_error=""
    for modelo in MODELOS:
        payload={"model":modelo,"messages":[{"role":"system","content":"Eres Capi Personal, asistente de Leonardo. Respondes en español claro y breve. Estás al frente; si necesitas enviar, borrar, publicar o gastar, pides permiso. Memoria local útil:\n"+memoria},{"role":"user","content":mensaje}],"temperature":0.6,"max_tokens":700}
        req=urllib.request.Request("https://integrate.api.nvidia.com/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+clave,"Content-Type":"application/json","Accept":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=45) as r: data=json.loads(r.read().decode())
            return data["choices"][0]["message"]["content"].strip(),"NVIDIA gratis"
        except urllib.error.HTTPError as e:
            ultimo_error=f"NVIDIA respondió error {e.code}; revisa clave o cuota gratis"
            if e.code not in (404,410): break
        except Exception:
            ultimo_error="no pude conectar con NVIDIA; revisa internet o clave"; break
    return None,ultimo_error
class H(SimpleHTTPRequestHandler):
    def enviar_json(self,obj):
        body=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(200); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        if self.path != "/chat": self.send_response(404); self.end_headers(); return
        n=int(self.headers.get("Content-Length",0)); raw=self.rfile.read(n)
        try: mensaje=json.loads(raw or b"{}").get("mensaje","").strip()
        except Exception: mensaje=""
        datos=cargar(); bajo=mensaje.lower()
        if bajo.startswith("recuerda "):
            nota=mensaje[9:].strip(); datos.setdefault("notas",[]).append(nota); guardar(datos); return self.enviar_json({"respuesta":"Guardado en tu PC: "+nota,"ia":"memoria local"})
        if "qué recuerdas" in bajo or "que recuerdas" in bajo or bajo=="memoria":
            notas=datos.get("notas",[]); return self.enviar_json({"respuesta":"Recuerdo esto en tu PC:\n"+"\n".join("- "+x for x in notas) if notas else "Todavía no guardo notas. Dime: recuerda ...","ia":"memoria local"})
        if any(x in bajo for x in ("actualízate","actualizate","busca actualización","busca actualizacion","actualiza tu código","actualiza tu codigo")):
            return self.enviar_json({"respuesta":actualizar(),"ia":"actualización local"})
        if any(x in bajo for x in ("correo","correos","gmail","bandeja de entrada","últimos correos","ultimos correos")):
            correos=ultimos_correos()
            if correos is None: return self.enviar_json({"respuesta":"Para leer tu Gmail solo lectura, crea una clave de aplicación de Google y pégala en gmail.txt: primera línea tu correo y segunda línea la clave de aplicación. No pongas tu contraseña normal ni la pegues en el chat. Guarda, apaga con Ctrl + C y vuelve a ejecutar py servidor.py.","ia":"gmail local"})
            if not correos: return self.enviar_json({"respuesta":"No pude leer Gmail. Revisa que IMAP esté activado y que gmail.txt tenga tu correo y una clave de aplicación válida. No pongas tu contraseña normal.","ia":"gmail local"})
            return self.enviar_json({"respuesta":"Últimos correos en tu Gmail:\n"+"\n".join(correos),"ia":"gmail solo lectura"})
        if any(x in bajo for x in ("qué archivos","que archivos","archivos tienes","lista archivos","mis archivos","archivos de mi pc","archivos puedo")) or bajo=="archivos":
            nombres=listar_archivos(); return self.enviar_json({"respuesta":"Archivos que puedo leer en tu PC:\n"+"\n".join("- "+x for x in nombres) if nombres else "Todavía no hay archivos en la carpeta archivos. Copia ahí un .txt, .md, .html o .py y dime: archivos","ia":"archivos locales"})
        if bajo.startswith("lee ") or "lee el archivo" in bajo or "abre el archivo" in bajo or "muéstrame" in bajo or "muestrame" in bajo:
            nombre=mensaje.split()[-1].strip(); contenido=leer_archivo(nombre)
            if contenido is None: return self.enviar_json({"respuesta":"No encontré ese archivo en la carpeta archivos. Dime: archivos","ia":"archivos locales"})
            return self.enviar_json({"respuesta":"Contenido de "+nombre+":\n"+contenido,"ia":"archivos locales"})
        if bajo.startswith("resume ") or "resume el archivo" in bajo or "resúmeme" in bajo or "resumeme" in bajo:
            nombre=mensaje.split()[-1].strip(); contenido=leer_archivo(nombre)
            if contenido is None: return self.enviar_json({"respuesta":"No encontré ese archivo en la carpeta archivos. Dime: archivos","ia":"archivos locales"})
            respuesta,ia=preguntar_nvidia("Resume este archivo de mi PC en español claro y breve. Archivo: "+nombre+"\n\n"+contenido,datos)
            if respuesta: return self.enviar_json({"respuesta":respuesta,"ia":ia+" + archivo local"})
        if bajo.startswith("olvida "):
            texto=mensaje[7:].strip().lower(); antes=len(datos.get("notas",[])); datos["notas"]=[x for x in datos.get("notas",[]) if texto not in x.lower()]; guardar(datos); return self.enviar_json({"respuesta":f"Borré {antes-len(datos['notas'])} nota(s) de tu PC.","ia":"memoria local"})
        respuesta,ia=preguntar_nvidia(mensaje,datos)
        if respuesta: return self.enviar_json({"respuesta":respuesta,"ia":ia})
        return self.enviar_json({"respuesta":"Todavía no puedo responder con IA porque "+ia+". Crea tu clave gratis en build.nvidia.com, pégala en el archivo clave-nvidia.txt de esta carpeta, guarda, apaga con Ctrl + C y vuelve a ejecutar py servidor.py. No pegues la clave en el chat.","ia":"sin conectar"})
print("Capi Personal local: http://localhost:8765")
print("NVIDIA:", "clave encontrada" if leer_clave() else "falta clave-nvidia.txt")
ThreadingHTTPServer(("127.0.0.1",8765),H).serve_forever()
