"use strict";

const ASSIST_NOTICE = "개인 프로필, 원문 후기, 내부 연구 결과 및 실제 결제 자료는 공개본에 포함되지 않습니다.";
let assistTarget = "rAssist";

function assistRender() {
  const el = document.getElementById(assistTarget);
  if (!el) return;
  el.textContent = ASSIST_NOTICE;
}

function assistSet(_ctx, target) {
  if (target) assistTarget = target;
  assistRender();
}

function assistAsk() {
  assistRender();
}

function assistFree() {
  assistRender();
}

function assistGo() {
  assistRender();
}
