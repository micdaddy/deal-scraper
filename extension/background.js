const BASE = ["http://127.0.0.1", "8090"].join(":");
const RADAR = BASE + "/deals";
const TARGET = RADAR;
let reloadTimer = null;

chrome.action.onClicked.addListener(async () => {
  try {
    const tabs = await chrome.tabs.query({ currentWindow: true });
    const activeTab = tabs.find(t => t.active);
    const radarTab = tabs.find(t => (t.url || "").startsWith(RADAR));
    const onRadar = Boolean(activeTab && (activeTab.url || "").startsWith(RADAR));

    if (onRadar) {
      const targetId = activeTab.id;
      fetch(BASE + "/api/deals/refresh", { method: "POST" }).catch(() => {});
      if (reloadTimer) clearTimeout(reloadTimer);
      setTimeout(() => { chrome.tabs.update(targetId, { url: TARGET }).catch(() => {}); }, 12000);
      reloadTimer = setTimeout(() => {
        reloadTimer = null;
        chrome.tabs.update(targetId, { url: TARGET }).catch(() => {});
      }, 36000);
      return;
    }

    if (radarTab) {
      await chrome.tabs.update(radarTab.id, { active: true, url: TARGET }).catch(() => {});
    } else {
      await chrome.tabs.create({ url: TARGET });
    }
  } catch (e) {}
});
