from pathlib import Path
from collections import defaultdict
from difflib import SequenceMatcher
import hashlib
import re
import unicodedata

TABLES = ('productos','sinonimos','precios_escala','clientes','historial_pedidos')

def norm(text):
    text = unicodedata.normalize('NFKD', str(text).casefold())
    text = re.sub(r'\blitro\s+y\s+medio\b', '1.5', text)
    text = re.sub(r'\bde\s+(?=\d)', '', text)
    return ' '.join(re.findall(r'[a-z0-9]+', ''.join(c for c in text if not unicodedata.combining(c))))

class Catalogo:
    def __init__(self, productos, sinonimos, precios_escala, clientes, historial_pedidos):
        self.productos = {p['sku']: p for p in productos}
        self.clientes = {c['cliente_id']: c for c in clientes}
        self.escalas = precios_escala
        self.historial = historial_pedidos
        self.alias = defaultdict(set)
        for p in productos:
            self.alias[norm(p['nombre'])].add(p['sku'])
            self.alias[norm(p['sku'])].add(p['sku'])
        for a in sinonimos:
            if a['sku'] not in self.productos: raise ValueError('Alias sin producto')
            self.alias[norm(a['alias'])].add(a['sku'])
        # Nombres genéricos documentados en políticas y ejemplos de problemas.
        # Derivar candidatos por nombre real, sin SKU fijo ni elegir una presentación.
        familias = {'coca':'kola norte','cocas':'kola norte','naranjitas':'naranjita',
                    'juguitos':'jugo huerto','manias':'mani salado','mania':'mani salado'}
        for alias, familia in familias.items():
            for p in productos:
                if familia in norm(p['nombre']): self.alias[alias].add(p['sku'])
        # Identificar nombres genericos compartidos por varios productos.
        grupos_genericos = defaultdict(set)

        for p in productos:
            palabras = norm(p['nombre']).split()

            if palabras:
                generico = palabras[0]
                grupos_genericos[generico].add(p['sku'])

        for generico, skus in grupos_genericos.items():
            if len(skus) > 1:
                self.alias[generico].update(skus)

        self.huella = 'sintetico'
    @classmethod
    def load(cls, path):
        import pyarrow.parquet as pq
        path = Path(path)
        files = [path / f'{t}.parquet' for t in TABLES]
        obj = cls(*(pq.read_table(p).to_pylist() for p in files))
        obj.huella = hashlib.sha256(b''.join(hashlib.sha256(p.read_bytes()).digest() for p in files)).hexdigest()
        return obj
    def opciones(self, texto):
        n = norm(texto)
        if n in self.alias: return sorted(self.alias[n])
        if not n: return []
        words = set(n.split())
        exactos = {sku for alias, skus in self.alias.items() if words <= set(alias.split()) for sku in skus}
        if exactos: return sorted(exactos)
        return []

    def verificar_ambiguedad(self, texto, candidatos, mensajes):
        """Verifica si el mensaje respalda una presentación específica."""

        candidatos = set(candidatos)

        if len(candidatos) != 1:
            return sorted(candidatos)

        sku = next(iter(candidatos))
        producto = self.productos.get(sku)

        if not producto:
            return []

        mensaje = norm(' '.join(mensajes))
        texto_normalizado = norm(texto)

        # Buscar menciones verificables de productos y alias.
        coincidencias = []

        for alias, skus in self.alias.items():
            if not alias or sku not in skus:
                continue

            patron = r'\b' + re.escape(alias) + r'\b'

            if re.search(patron, mensaje):
                coincidencias.append((alias, set(skus)))

        if not coincidencias:
            return self.resolver(texto, sorted(candidatos))

        # Priorizar menciones específicas sobre nombres genéricos.
        longitud_maxima = max(
            len(alias.split())
            for alias, _ in coincidencias
        )

        opciones = set()

        for alias, skus in coincidencias:
            if len(alias.split()) == longitud_maxima:
                opciones.update(skus)

        opciones = opciones or candidatos

        # Usar la presentación mencionada en el texto
        # únicamente si también aparece en el mensaje original.
        numeros = set(
            re.findall(r'\b\d+\b', texto_normalizado)
        )

        numeros_mensaje = set(
            re.findall(r'\b\d+\b', mensaje)
        )

        numeros &= numeros_mensaje

        if len(opciones) > 1 and numeros:
            compatibles = set()

            for candidato in opciones:
                presentacion = norm(
                    self.productos[candidato]['presentacion']
                )

                numeros_presentacion = set(
                    re.findall(r'\b\d+\b', presentacion)
                )

                if numeros <= numeros_presentacion:
                    compatibles.add(candidato)

            if compatibles:
                opciones = compatibles

        return sorted(opciones)

    
    def resolver(self, texto, propuestos):
        """Coincidencias verificables primero; el LLM solo desambigua nombres no registrados."""
        directos = self.opciones(texto)
        if directos: return directos
        n=norm(texto)
        if not n: return []
        validos = {s for s in propuestos if s in self.productos}
        # Si hay una errata cercana a varias presentaciones, no elegir por intuición.
        scores = {}
        for a, skus in self.alias.items():
            if not a: continue
            # Evitar confundir identificadores SKU con palabras de clientes.
            if len(a) <= 3: continue
            score = SequenceMatcher(None,n,a).ratio()
            for sku in skus: scores[sku]=max(scores.get(sku,0),score)
        mejor=max(scores.values(),default=0)
        # Similaridad alta como evidencia de ambigüedad, no para elegir sin el LLM.
        cercanos={sku for sku,score in scores.items() if score>=.86 and score>=mejor-.035}
        if len(cercanos)>1 and not validos: return sorted(cercanos)
        if validos and cercanos and not (validos & cercanos): return sorted(validos | cercanos)
        if len(validos)!=1: return sorted(validos)
        # Un SKU existente no basta: una identificación única debe tener respaldo
        # léxico, incluso si el LLM fue manipulado. Alias totalmente nuevos sin
        # evidencia suficiente quedan pendientes en lugar de confirmar por intuición.
        sku=next(iter(validos))
        stop={'de','la','el','los','las','y','un','una','ml','l','g','lb','sobre'}
        words=[w for w in n.split() if w not in stop and not w.isdigit()]
        for alias, skus in self.alias.items():
            if sku not in skus or len(alias)<=3: continue
            aw=[w for w in alias.split() if w not in stop and not w.isdigit()]
            if not words or not aw: continue
            coverage=sum(max(SequenceMatcher(None,w,v).ratio() for v in aw)>=.80 for w in words)/len(words)
            if coverage>=.67 or SequenceMatcher(None,n,alias).ratio()>=.78:
                return [sku]
        return []
    def contexto(self):
        aliases = defaultdict(list)
        for a, skus in self.alias.items():
            for sku in skus: aliases[sku].append(a)
        return [{**{k:p[k] for k in ('sku','nombre','marca','presentacion','unidad_venta','categoria')}, 'alias':sorted(aliases[sku])} for sku,p in self.productos.items()]
    def ultimo(self, cliente, fecha):
        rows = [r for r in self.historial if r['cliente_id']==cliente and r['estado']=='entregado' and str(r['fecha_entrega'])[:10] <= fecha.isoformat()]
        if not rows: return []
        last = max(rows,key=lambda r:(str(r['fecha_entrega']),r['pedido_id']))['pedido_id']
        return [r for r in rows if r['pedido_id']==last]
