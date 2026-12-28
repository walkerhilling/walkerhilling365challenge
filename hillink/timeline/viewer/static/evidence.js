var EV = window.EV || { legacy: false, view: "find" };
EV.legacy = false;
window.EV = EV;

function renderEvidence() {
  const root = document.querySelector("#evidenceView");
  if (root) root.textContent = "공개본에는 내부 파일럿 근거 자료가 포함되지 않습니다.";
}

function evOpen() {
  if (typeof setMode === "function") setMode("evidence");
}

function goWeak() {
  if (typeof setMode === "function") setMode("evidence");
}
