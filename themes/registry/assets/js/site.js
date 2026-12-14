(() => {
  const root = document.documentElement;
  root.classList.add("js");

  const savedTheme = () => {
    try { return localStorage.getItem("registry-theme"); }
    catch { return null; }
  };
  const stored = savedTheme();
  if (["light", "dark"].includes(stored)) root.dataset.theme = stored;

  document.addEventListener("DOMContentLoaded", () => {
    const color = matchMedia("(prefers-color-scheme: dark)");
    const isDark = () => root.dataset.theme === "dark" || (root.dataset.theme === "system" && color.matches);
    const theme = document.querySelector(".theme-toggle");
    theme.hidden = false;
    const nameTheme = () => theme.setAttribute("aria-label", isDark() ? "Switch to light theme" : "Switch to dark theme");
    nameTheme();
    color.addEventListener("change", nameTheme);
    theme.addEventListener("click", () => {
      root.dataset.theme = isDark() ? "light" : "dark";
      try { localStorage.setItem("registry-theme", root.dataset.theme); } catch { /* current page theme still applies */ }
      nameTheme();
    });

    const navigation = document.querySelector(".primary-nav");
    const menu = document.querySelector(".menu-toggle");
    navigation.id = "primary-navigation";
    menu.setAttribute("aria-controls", navigation.id);
    menu.hidden = false;
    const showMenu = (expanded) => {
      navigation.classList.toggle("open", expanded);
      menu.setAttribute("aria-expanded", expanded);
    };
    menu.addEventListener("click", () => showMenu(menu.getAttribute("aria-expanded") !== "true"));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
        showMenu(false);
        menu.focus();
      }
    });
    document.querySelector("#version-select")?.addEventListener("change", (event) => {
      if (event.target.value) location.assign(event.target.value);
    });

    for (const code of document.querySelectorAll(".prose pre > code")) {
      if (!navigator.clipboard) continue;
      const pre = code.parentElement;
      const wrapper = document.createElement("div");
      wrapper.className = "copy-block";
      pre.before(wrapper);
      const copy = document.createElement("button");
      copy.type = "button";
      copy.className = "button secondary copy-code";
      copy.textContent = "Copy";
      copy.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(code.textContent);
          copy.textContent = "Copied";
        } catch {
          copy.textContent = "Copy failed";
        }
        setTimeout(() => { copy.textContent = "Copy"; }, 1600);
      });
      wrapper.append(pre, copy);
    }

    const diagrams = [...document.querySelectorAll(".mermaid-source")];
    if (diagrams.length) {
      const script = document.createElement("script");
      script.src = "/vendor/mermaid.min.js";
      script.addEventListener("load", async () => {
        window.mermaid.initialize({ startOnLoad: false, securityLevel: "sandbox", theme: "neutral", maxTextSize: 10000 });
        for (const [index, source] of diagrams.entries()) {
          try {
            const result = await window.mermaid.render("diagram-" + index, source.textContent);
            source.nextElementSibling.innerHTML = result.svg;
            source.hidden = true;
          } catch { /* source remains visible */ }
        }
      });
      document.head.append(script);
    }
    setupCatalog();
    if (document.querySelector("#search-form")) setupSearch();
  });

  function setupCatalog() {
    const form = document.querySelector("#catalog-filters");
    if (!form) return;
    form.hidden = false;
    const rows = [...document.querySelectorAll(".catalog tbody tr")];
    const query = document.querySelector("#catalog-query");
    const status = document.querySelector("#catalog-status");
    const domain = document.querySelector("#catalog-domain");
    const count = document.querySelector("#catalog-count");
    const update = () => {
      const words = query.value.toLowerCase().trim().split(/\s+/);
      let visible = 0;
      for (const row of rows) {
        const searchable = row.dataset.query.toLowerCase();
        row.hidden = (status.value && row.dataset.status !== status.value)
          || (domain.value && !row.dataset.domains.split("|").includes(domain.value))
          || !words.every((word) => searchable.includes(word));
        if (!row.hidden) visible++;
      }
      count.textContent = visible === 1 ? "1 standard" : visible + " standards";
    };
    form.addEventListener("input", update);
    form.addEventListener("submit", (event) => event.preventDefault());
    form.addEventListener("reset", () => setTimeout(update));
    update();
  }

  async function setupSearch() {
    const form = document.querySelector("#search-form");
    const status = document.querySelector("#search-status");
    const results = document.querySelector("#search-results");
    const more = document.querySelector("#search-more");
    const query = document.querySelector("#search-query");
    let request = 0;
    let shown = 0;
    let matches = [];
    const params = new URLSearchParams(location.search);
    query.value = params.get("q") || "";
    form.elements.archive.checked = params.get("archive") === "1";
    const showNext = async () => {
      const revision = request;
      const start = shown;
      const end = Math.min(matches.length, start + 12);
      more.disabled = true;
      try {
        const items = await Promise.all(matches.slice(start, end).map((result) => result.data()));
        if (revision !== request) return;
        for (const item of items) {
          const li = document.createElement("li");
          const link = document.createElement("a");
          const href = new URL(item.url, location.origin);
          if (href.origin !== location.origin) continue;
          link.href = href.pathname + href.hash;
          link.textContent = item.meta.title || href.pathname;
          const excerpt = document.createElement("p");
          const parsed = new DOMParser().parseFromString(item.excerpt, "text/html");
          for (const node of parsed.body.childNodes) {
            if (node.nodeName === "MARK") {
              const mark = document.createElement("mark");
              mark.textContent = node.textContent;
              excerpt.append(mark);
            } else {
              excerpt.append(node.textContent);
            }
          }
          li.append(link, excerpt);
          results.append(li);
        }
        shown = end;
        more.hidden = shown === matches.length;
      } catch {
        if (revision === request) status.textContent = "Some results could not be loaded.";
      } finally {
        more.disabled = false;
      }
    };
    more.addEventListener("click", showNext);
    try {
      const engine = await import("/pagefind/pagefind.js");
      await engine.options({ baseUrl: "/" });
      const facets = await engine.filters();
      for (const name of ["Standard", "Domain", "Type", "Status", "Version"]) {
        if (!facets[name]) continue;
        const label = document.createElement("label");
        const text = document.createElement("span");
        text.textContent = name;
        text.id = "search-filter-" + name;
        const select = document.createElement("select");
        select.name = name;
        select.setAttribute("aria-labelledby", text.id);
        select.append(new Option("All", ""));
        for (const value of Object.keys(facets[name]).sort()) select.append(new Option(value, value));
        select.value = params.get(name) || "";
        if (select.selectedIndex < 0) select.selectedIndex = 0;
        label.append(text, select);
        document.querySelector("#search-filters").append(label);
      }
      form.hidden = false;
      const find = async () => {
        const revision = ++request;
        results.replaceChildren();
        more.hidden = true;
        shown = 0;
        const filters = {};
        const state = new URLSearchParams();
        const input = query.value.trim();
        if (input) state.set("q", input);
        if (form.elements.archive.checked) state.set("archive", "1");
        else filters.Scope = { none: ["historical", "draft"] };
        for (const select of form.querySelectorAll("select")) {
          if (select.value) {
            filters[select.name] = select.value;
            state.set(select.name, select.value);
          }
        }
        history.replaceState(null, "", location.pathname + (state.size ? "?" + state.toString() : ""));
        if (!input) {
          status.textContent = "";
          return;
        }
        status.textContent = "Searching…";
        try {
          const result = await engine.search(input, { filters });
          if (revision !== request) return;
          matches = result.results;
          status.textContent = matches.length === 1 ? "1 result" : matches.length + " results";
          await showNext();
        } catch {
          if (revision === request) status.textContent = "Search could not load. Browse the standards catalog.";
        }
      };
      form.addEventListener("submit", (event) => { event.preventDefault(); find(); });
      form.addEventListener("change", (event) => { if (event.target !== query) find(); });
      if (query.value) await find();
    } catch {
      status.textContent = "The search index could not be loaded. Browse the standards catalog.";
    }
  }
})();
