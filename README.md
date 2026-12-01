# decoupe-carte

Skill pour agents (Claude Code et compatibles) : fabriquer un fond de carte vectoriel léger pour un site web, à partir du trait de côte Natural Earth (domaine public).

*English: an agent skill that turns Natural Earth coastlines into a single lightweight SVG path (30–50 KB gzipped). It clips to the useful frame, simplifies finely where the site zooms and coarsely elsewhere, and projects to Mercator expressed in degrees, so zooming is just a `viewBox` change and can be driven by scroll. Documentation is in French.*

- Un seul chemin SVG pour toutes les terres, de 30 à 50 Ko compressés.
- Simplification fine là où le site zoome, grossière ailleurs.
- Projection de Mercator exprimée en degrés : zoomer revient à changer le `viewBox`, ce qui se pilote au défilement.
- Python (bibliothèque standard uniquement) et un module JS sans dépendance.

## Installer

```bash
git clone https://github.com/solapploi/decoupe-carte ~/.claude/skills/decoupe-carte
```

La méthode complète est dans [SKILL.md](SKILL.md).

## Essai rapide

```bash
sh scripts/telecharger.sh ~/natural-earth 10m
```

```bash
python3 -I scripts/decouper.py exemples/antilles-atlantique.json exemples/carte.js ~/natural-earth/ne_10m_land.geojson ~/natural-earth/ne_10m_minor_islands.geojson
```

```bash
python3 -m http.server 8000
```

Puis ouvrir `http://localhost:8000/exemples/demo.html`.

## Licence

- Code : MIT.
- Données Natural Earth : domaine public. Elles ne sont pas incluses dans ce dépôt.
