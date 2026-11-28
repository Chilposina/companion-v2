#!/usr/bin/env python3
"""Ve EXACTAMENTE que devuelve el modelo, sin validar nada."""
import json, sys, urllib.request
from companion_v2.extraer import PROMPT_EXTRACCION

PUERTO = int(sys.argv[1]) if len(sys.argv) > 1 else 8093

FRASES = [
    "Ayer comi con mi hija Maria y mi hermano Pedro, y la Rosa de al lado estuvo insoportable",
    "Mi polola Camila me llamo preocupada",
    "Fui al doctor con mi mama",
    "La vecina me trajo pan",
    "Me cae mal el señor del kiosco",
]

def generar(prompt):
    cuerpo = json.dumps({"messages":[
        {"role":"system","content":"Responde SOLO JSON valido. No converses."},
        {"role":"user","content":prompt}],
        "temperature":0.0,"max_tokens":300,"stream":False}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{PUERTO}/v1/chat/completions",
                                 data=cuerpo, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]

for f in FRASES:
    print("="*70)
    print("FRASE:", f)
    print("-"*70)
    print(generar(PROMPT_EXTRACCION.replace("__TEXTO__", f)))
    print()
