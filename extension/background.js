const BASE = ["http://127.0.0.1", "8090"].join(":");
const RADAR = BASE + "/deals";
const OFFLINE = chrome.runtime.getURL("deal_scraper_live.html");
let reloadTimer = null;

async function resolveTarget() {
  try {
    const res = await fetch(RADAR, { method: "HEAD" });
    if (res.ok) return RADAR;
  } catch (e) {}
  return OFFLINE;
}

chrome.action.onClicked.addListener(async () => {
  try {
    const target = await resolveTarget();
    const tabs = await chrome.tabs.query({ currentWindow: true });
    const activeTab = tabs.find(t => t.active);
    const radarTab = tabs.find(t => (t.url || "").startsWith(RADAR) || (t.url || "") === OFFLINE);
    const onRadar = Boolean(activeTab && ((activeTab.url || "").startsWith(RADAR) || (activeTab.url || "") === OFFLINE));

    if (onRadar && target === RADAR) {
      const targetId = activeTab.id;
      fetch(BASE + "/api/deals/refresh", { method: "POST" }).catch(() => {});
      if (reloadTimer) clearTimeout(reloadTimer);
      setTimeout(() => { chrome.tabs.update(targetId, { url: target }).catch(() => {}); }, 12000);
      reloadTimer = setTimeout(() => {
        reloadTimer = null;
        chrome.tabs.update(targetId, { url: target }).catch(() => {});
      }, 36000);
      return;
    }

    if (radarTab) {
      await chrome.tabs.update(radarTab.id, { active: true, url: target }).catch(() => {});
    } else {
      await chrome.tabs.create({ url: target });
    }
  } catch (e) {}
});