// Afficher et piloter un fond de carte produit par decouper.py.
// Le tracé est en Mercator exprimé en degrés : x = longitude, y = -Mercator(latitude).
// Le SVG se construit une fois ; zoomer ou reculer ne change que le viewBox, ce qui
// permet de piloter la carte au défilement sans rien recalculer.
// Module ES sans dépendance.

const RAD = Math.PI / 180;
const SVGNS = 'http://www.w3.org/2000/svg';

export const versY = (lat) => -Math.log(Math.tan(Math.PI / 4 + (lat * RAD) / 2)) / RAD;
export const versLat = (y) => (2 * Math.atan(Math.exp(-y * RAD)) - Math.PI / 2) / RAD;
/** [longitude, latitude] vers un point de la carte. */
export const projeter = ([lon, lat]) => [lon, versY(lat)];

/** Étendue géographique d'une vue : [lon min, lat min, lon max, lat max]. À comparer au cadre. */
export function limites(vb) {
  return [vb.x, versLat(vb.y + vb.h), vb.x + vb.w, versLat(vb.y)];
}

/** 14.6769 → « 14°41' N ». `pos` et `neg` : lettres des hémisphères (N/S, E/O ou E/W). */
export function dms(v, pos, neg) {
  const a = Math.abs(v);
  let d = Math.floor(a), m = Math.round((a - d) * 60);
  if (m === 60) { d += 1; m = 0; }
  if (!d && !m) return '0°';
  return `${d}°${m ? String(m).padStart(2, '0') + "'" : ''} ${v >= 0 ? pos : neg}`;
}

/**
 * Vue aux proportions de l'écran qui contient un cadrage.
 * cadrage : { bureau, tablette?, mobile? }, chacun [cx, cy, largeur, hauteur, largeurMax?]
 * en degrés Mercator (cy = versY(latitude du centre)). largeurMax évite de montrer le
 * bord des données sur un écran très large.
 */
export function cadrer(cadrage, W, H, { mobile = 760, tablette = 1100 } = {}) {
  const mode = W <= mobile && cadrage.mobile ? 'mobile' : W < tablette && cadrage.tablette ? 'tablette' : 'bureau';
  const [cx, cy, bw, bh, wMax = Infinity] = cadrage[mode];
  const r = W / H;
  const w = Math.min(Math.max(bw, bh * r), wMax), h = w / r;
  return { x: cx - w / 2, y: cy - h / 2, w, h };
}

/**
 * Passage d'une vue a à une vue b (t de 0 à 1), ancré sur un point de la carte :
 * la largeur varie en échelle logarithmique (le zoom paraît régulier) et l'ancre
 * glisse de sa place à l'écran dans a vers sa place dans b.
 */
export function entre(a, b, t, ancre) {
  const [ax, ay] = ancre;
  const fa = [(ax - a.x) / a.w, (ay - a.y) / a.h], fb = [(ax - b.x) / b.w, (ay - b.y) / b.h];
  const w = a.w * Math.pow(b.w / a.w, t), h = a.h * Math.pow(b.h / a.h, t);
  const fx = fa[0] + (fb[0] - fa[0]) * t, fy = fa[1] + (fb[1] - fa[1]) * t;
  return { x: ax - fx * w, y: ay - fy * h, w, h };
}

/** Arc en courbe de Bézier entre deux points de la carte (trajet, liaison). */
export function arc([x1, y1], [x2, y2], courbe = 0.14) {
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
  return `M${x1},${y1} Q${mx + (y2 - y1) * courbe},${my - (x2 - x1) * courbe} ${x2},${y2}`;
}

const PAS = [1 / 12, 1 / 6, 0.25, 0.5, 1, 2, 5, 10, 20];
/** Méridiens et parallèles ronds, espacés d'au moins `ecart` pixels. */
export function grille(vb, W, ecart = 170) {
  const pas = PAS.find((p) => (p / vb.w) * W >= ecart) || 20;
  const lons = [], lats = [];
  for (let lon = Math.ceil(vb.x / pas) * pas; lon < vb.x + vb.w; lon += pas) lons.push(lon);
  const haut = versLat(Math.max(vb.y, -85)), bas = versLat(Math.min(vb.y + vb.h, 85));
  for (let lat = Math.ceil(bas / pas) * pas; lat < haut; lat += pas) lats.push(lat);
  return { pas, lons, lats };
}

const KM = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000];
/** Barre d'échelle exacte à la latitude du centre de la vue : longueur ronde d'au moins `min` px. */
export function echelle(vb, W, min = 60) {
  const lat = versLat(vb.y + vb.h / 2);
  const kmParPx = (vb.w / W) * 111.32 * Math.cos(lat * RAD);
  const km = KM.find((k) => k / kmParPx >= min) || KM[KM.length - 1];
  return { km, px: Math.round(km / kmParPx) };
}

/**
 * Carte SVG minimale : mer, quadrillage, terres. Les étiquettes et les points se posent
 * en HTML par-dessus, à la position donnée par `px()`, pour rester nets et lisibles.
 */
export class CarteSVG {
  /**
   * @param {HTMLElement} el conteneur, en position relative, avec une hauteur
   * @param {string} terres chemin TERRES produit par decouper.py
   * @param {{quadrillage?: boolean}} o
   */
  constructor(el, terres, { quadrillage = true } = {}) {
    this.el = el;
    this.quadrillage = quadrillage;
    const svg = document.createElementNS(SVGNS, 'svg');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    // Le viewBox suit toujours les proportions de l'écran (cadrer), donc pas de déformation.
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block';
    svg.innerHTML = `<rect class="carte-mer" x="-200" y="-90" width="400" height="180"/>
      <g class="carte-grille"></g>
      <path class="carte-terres" d="${terres}" vector-effect="non-scaling-stroke"/>
      <g class="carte-dessus"></g>`;
    this.svg = svg;
    this.grilleEl = svg.querySelector('.carte-grille');
    /** Groupe libre pour les trajets : voir la note sur leur épaisseur dans `vue()`. */
    this.dessus = svg.querySelector('.carte-dessus');
    el.prepend(svg);
  }

  /** Position en pixels, dans le conteneur, d'un point de la carte. */
  px([x, y]) {
    return [((x - this.vb.x) / this.vb.w) * this.W, ((y - this.vb.y) / this.vb.h) * this.H];
  }

  vue(vb) {
    const W = this.el.clientWidth, H = this.el.clientHeight;
    if (!W || !H) return;
    this.W = W; this.H = H; this.vb = vb;
    this.svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
    // Les trajets animés par pathLength + stroke-dashoffset ne supportent pas
    // vector-effect="non-scaling-stroke" (le tiret se casse) : leur épaisseur se donne
    // donc en unités de carte, recalculée à chaque vue.
    const k = vb.w / W;
    this.dessus.querySelectorAll('[data-epaisseur]').forEach((c) => {
      c.style.strokeWidth = String(Number(c.dataset.epaisseur) * k);
    });
    if (this.quadrillage) {
      const { lons, lats } = grille(vb, W);
      this.grilleEl.innerHTML = lons.map((l) => `<line x1="${l}" y1="-90" x2="${l}" y2="90"/>`).join('')
        + lats.map((l) => `<line x1="-200" y1="${versY(l)}" x2="200" y2="${versY(l)}"/>`).join('');
      this.grilleEl.querySelectorAll('line').forEach((n) => n.setAttribute('vector-effect', 'non-scaling-stroke'));
    }
  }
}
