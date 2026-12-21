// Magik Outfit: tiny DOM helper shared by the picker (outfit_ui.js) and the gallery
// shell (gallery_popup.js). The gallery must not import the picker module: the picker
// imports the gallery, so that would be a cycle. All dynamic text goes through textContent
// here - catalog data is untrusted, never HTML.
export function el(doc, tag, props = {}, children = []) {
  const node = doc.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2).toLowerCase(), v);
    else node.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of [].concat(children)) if (c) node.append(c);
  return node;
}