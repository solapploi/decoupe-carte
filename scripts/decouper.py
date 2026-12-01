#!/usr/bin/env python3
"""Découpe un fond de carte vectoriel léger dans Natural Earth (ou tout GeoJSON de polygones).

Usage :
  python3 -I decouper.py <reglages.json> <sortie.js|.json|.svg> <source.geojson> [<source.geojson> …]

Étapes, pour chaque polygone des sources :
  1. écarter ce qui ne touche pas le cadre ;
  2. découper au cadre (Sutherland-Hodgman, en longitude et latitude) ;
  3. choisir la règle de la zone d'après le centre du polygone découpé ;
  4. simplifier (Douglas-Peucker) avec la tolérance de la règle ;
  5. projeter en Mercator exprimé en degrés : x = longitude, y = -Mercator(latitude) ;
  6. écarter les îlots plus petits que l'aire minimale de la règle ;
  7. écrire un chemin SVG unique, arrondi au nombre de décimales de la règle.

Seuls les contours extérieurs sont gardés : les trous (lacs intérieurs) sont ignorés.
Bibliothèque standard uniquement.
"""
import gzip, json, math, sys


def merc(lon, lat):
    lat = max(min(lat, 85), -85)
    return lon, -math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def dans(boite, lon, lat):
    return boite[0] <= lon <= boite[2] and boite[1] <= lat <= boite[3]


def clip(poly, boite):
    """Sutherland-Hodgman sur un rectangle (lon min, lat min, lon max, lat max)."""
    def couper(pts, dedans, inter):
        out = []
        for i, cur in enumerate(pts):
            prev = pts[i - 1]
            if dedans(cur):
                if not dedans(prev):
                    out.append(inter(prev, cur))
                out.append(cur)
            elif dedans(prev):
                out.append(inter(prev, cur))
        return out

    x0, y0, x1, y1 = boite

    def ix(a, b, x):
        t = (x - a[0]) / (b[0] - a[0])
        return (x, a[1] + t * (b[1] - a[1]))

    def iy(a, b, y):
        t = (y - a[1]) / (b[1] - a[1])
        return (a[0] + t * (b[0] - a[0]), y)

    pts = poly
    for dedans, inter in ((lambda p: p[0] >= x0, lambda a, b: ix(a, b, x0)),
                          (lambda p: p[0] <= x1, lambda a, b: ix(a, b, x1)),
                          (lambda p: p[1] >= y0, lambda a, b: iy(a, b, y0)),
                          (lambda p: p[1] <= y1, lambda a, b: iy(a, b, y1))):
        if not pts:
            break
        pts = couper(pts, dedans, inter)
    return pts


def dp(pts, tol):
    """Douglas-Peucker, sans récursion (les côtes fines dépassent la pile de Python)."""
    n = len(pts)
    if n < 3:
        return list(pts)
    garde = [False] * n
    garde[0] = garde[-1] = True
    pile = [(0, n - 1)]
    while pile:
        i0, i1 = pile.pop()
        a, b = pts[i0], pts[i1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        norme = math.hypot(dx, dy) or 1e-12
        dmax, idx = 0, 0
        for i in range(i0 + 1, i1):
            d = abs(dy * pts[i][0] - dx * pts[i][1] + b[0] * a[1] - b[1] * a[0]) / norme
            if d > dmax:
                dmax, idx = d, i
        if dmax > tol:
            garde[idx] = True
            pile.append((i0, idx))
            pile.append((idx, i1))
    return [p for p, g in zip(pts, garde) if g]


def regle(poly, reglages):
    lon = sum(p[0] for p in poly) / len(poly)
    lat = sum(p[1] for p in poly) / len(poly)
    for r in reglages.get("regles", []):
        if any(dans(b, lon, lat) for b in r.get("boites", [])):
            return r
        if "lat_hors" in r and not (r["lat_hors"][0] <= lat <= r["lat_hors"][1]):
            return r
    return reglages["defaut"]


def anneaux(geom):
    if geom["type"] == "Polygon":
        yield geom["coordinates"][0]
    elif geom["type"] == "MultiPolygon":
        for p in geom["coordinates"]:
            yield p[0]


def main(fichier_reglages, sortie, *sources):
    if not sources:
        sys.exit(__doc__)
    reglages = json.load(open(fichier_reglages, encoding="utf-8"))
    cadre = reglages["cadre"]
    chemins, compte = [], {}

    for f in sources:
        for feat in json.load(open(f, encoding="utf-8"))["features"]:
            if not feat.get("geometry"):
                continue
            for ring in anneaux(feat["geometry"]):
                ring = [tuple(p[:2]) for p in ring]
                xs = [p[0] for p in ring]
                ys = [p[1] for p in ring]
                if max(xs) < cadre[0] or min(xs) > cadre[2] or max(ys) < cadre[1] or min(ys) > cadre[3]:
                    continue
                c = clip(ring, cadre)
                if len(c) < 3:
                    continue
                r = regle(c, reglages)
                tol, dec = r["tolerance"], r["decimales"]
                # Anneau fermé : couper au point le plus éloigné du premier, simplifier chaque moitié.
                k = max(range(len(c)), key=lambda i: (c[i][0] - c[0][0]) ** 2 + (c[i][1] - c[0][1]) ** 2)
                s = dp(c[:k + 1], tol)[:-1] + dp(c[k:] + [c[0]], tol)
                if len(s) < 4:
                    continue
                pr = [merc(*p) for p in s]
                aire = abs(sum(pr[i][0] * pr[i - 1][1] - pr[i - 1][0] * pr[i][1] for i in range(len(pr)))) / 2
                if aire < r["aire_min"]:
                    continue
                chemins.append("M" + "L".join(f"{x:.{dec}f},{y:.{dec}f}" for x, y in pr) + "Z")
                nom = r.get("nom", "défaut")
                compte[nom] = compte.get(nom, 0) + 1

    terres = " ".join(chemins)
    lieux = {k: [round(v, 4) for v in merc(*lonlat)] for k, lonlat in reglages.get("lieux", {}).items()}
    x0, y_bas = merc(cadre[0], cadre[1])
    x1, y_haut = merc(cadre[2], cadre[3])
    vb = [round(x0, 4), round(y_haut, 4), round(x1 - x0, 4), round(y_bas - y_haut, 4)]

    entete = "Fond de carte : Natural Earth (domaine public), Mercator en degrés. Généré par decouper.py."
    if sortie.endswith(".json"):
        contenu = json.dumps({"terres": terres, "lieux": lieux, "cadre": cadre, "viewBox": vb}, ensure_ascii=False)
    elif sortie.endswith(".svg"):
        contenu = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(map(str, vb))}">'
                   f'<!-- {entete} --><path d="{terres}"/></svg>\n')
    else:
        contenu = (f"// {entete}\n"
                   f"export const TERRES = {json.dumps(terres)};\n"
                   f"export const LIEUX = {json.dumps(lieux)};\n"
                   f"export const CADRE = {json.dumps(cadre)};\n")
    with open(sortie, "w", encoding="utf-8") as o:
        o.write(contenu)

    octets = contenu.encode("utf-8")
    print(f"{len(chemins)} tracés · {len(octets) // 1024} Ko · {len(gzip.compress(octets)) // 1024} Ko compressés")
    for nom, n in compte.items():
        print(f"  {nom} : {n}")

    # Chaque vue du site doit tenir dans le cadre, sinon le bord des données se voit.
    for nom, v in reglages.get("vues", {}).items():
        hors = [cote for cote, ok in (("ouest", v[0] >= cadre[0]), ("sud", v[1] >= cadre[1]),
                                      ("est", v[2] <= cadre[2]), ("nord", v[3] <= cadre[3])) if not ok]
        if hors:
            print(f"ATTENTION vue « {nom} » hors du cadre : {', '.join(hors)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
