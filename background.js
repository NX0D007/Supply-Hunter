// ===== SIDE PANEL =====
// Clic sur l'icône SupplyHunter -> ouvre le panneau à droite du navigateur
// (au lieu du petit popup). Le panneau reste ouvert pendant la navigation.

chrome.sidePanel
  .setPanelBehavior({ openPanelOnActionClick: true })
  .catch((error) => console.error(error));
