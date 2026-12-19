/* MuLabs shared header and footer. Edit the lists here and every page updates.
   Adding a product: add a card on the home page and a folder under /products/. */
(function () {
  var NAV = [
    ["Products", "/#products"],
    ["Steppe", "/products/steppe/"],
    ["About", "/about/"],
    ["Contact", "/contact/"]
  ];
  var FOOT = [
    ["About", "/about/"],
    ["Contact", "/contact/"],
    ["MarketPlayground", "https://marketplayground-web.onrender.com"],
    ["Instagram", "https://www.instagram.com/mulabs_/"],
    ["Privacy", "/privacy/"],
    ["Terms", "/terms/"]
  ];
  function links(list) {
    return list.map(function (l) {
      var here = location.pathname === l[1] ? ' aria-current="page"' : "";
      return '<a href="' + l[1] + '"' + here + ">" + l[0] + "</a>";
    }).join("");
  }
  var h = document.getElementById("site-header");
  if (h) h.outerHTML =
    '<header class="site-header"><div class="wrap">' +
    '<a class="brand" href="/" aria-label="MuLabs home">MuLabs</a>' +
    '<nav class="nav" aria-label="Main">' + links(NAV) + "</nav></div></header>";
  var f = document.getElementById("site-footer");
  if (f) f.outerHTML =
    '<footer class="site-footer"><div class="wrap">' +
    "<div>&copy; " + new Date().getFullYear() + " MuLabs LLC</div>" +
    '<nav aria-label="Footer">' + links(FOOT) + "</nav></div></footer>";
})();
