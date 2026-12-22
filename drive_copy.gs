/**
 * 모두의 점빵 보관 파일을 내 구글 드라이브로 매일 복사 (Google Apps Script)
 *
 * 쓰는 법: script.google.com에서 새 프로젝트를 만들어 이 내용을 전부 붙여 넣고,
 * 위쪽에서 '처음한번'을 골라 실행 → 권한 허용. 그 뒤로는 매일 아침 저절로 돎.
 * GitHub 공개 보관함(Releases)에서 암호화된 파일을 받아 오기만 함. 구글 키나 비밀번호를 어디에도 넣지 않음.
 */
const BASE = 'https://github.com/mapcityne/restaurant-owner-watch/releases/download/';
const FOLDER = '모두의점빵_백업';
const START = '2026-12-22';   // 보관을 시작한 날
const KEEP_BACKUPS = 4;       // 전체 백업은 최근 몇 번치만 남길지(날짜별 원본은 안 지움)

function 처음한번() {
  ScriptApp.getProjectTriggers().forEach(t => {
    if (t.getHandlerFunction() === '매일복사') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('매일복사').timeBased().everyDays(1).atHour(9).inTimezone('Asia/Seoul').create();
  매일복사();
}

function 매일복사() {
  const began = Date.now();
  const props = PropertiesService.getScriptProperties();
  let id = props.getProperty('folder'), folder = null;
  if (id) { try { folder = DriveApp.getFolderById(id); if (folder.isTrashed()) folder = null; } catch (e) { folder = null; } }
  if (!folder) { folder = DriveApp.createFolder(FOLDER); props.setProperty('folder', folder.getId()); }
  const have = {};
  for (const it = folder.getFiles(); it.hasNext();) { const f = it.next(); have[f.getName()] = f; }

  let n = 0;
  const days = dayList(START, Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy-MM-dd'));
  // 전체 백업: 최근 30일 안의 것(7일마다 하나). 한 번에 여러 조각일 수 있음
  for (const d of days.slice(-30)) {
    for (let p = 1; p <= 50; p++) {
      const r = copy(folder, have, 'backup', 'state-' + d + '.part' + p + '.enc');
      if (r < 0) break;
      n += r;
    }
  }
  // 날짜별 원본: 최근 60일 중 아직 없는 날만(며칠 멈췄어도 따라잡음)
  for (const d of days.slice(-60)) {
    if (Date.now() - began > 4.5 * 60 * 1000) break;   // 실행 한도 6분 전에 멈추고 나머지는 내일
    n += Math.max(0, copy(folder, have, 'archive-' + d.slice(0, 4), 'raw-' + d + '.enc'));
  }
  // 이 프로그램이 넣은 오래된 전체 백업만 휴지통으로
  const sets = [...new Set(Object.keys(have).map(backupDay).filter(Boolean))].sort();
  const old = sets.slice(0, Math.max(0, sets.length - KEEP_BACKUPS));
  Object.keys(have).forEach(name => { if (old.includes(backupDay(name))) have[name].setTrashed(true); });
  console.log('새로 복사한 파일 ' + n + '개, 폴더: ' + folder.getUrl());
}

function backupDay(name) {
  const m = /^state-(\d{4}-\d\d-\d\d)\.part\d+\.enc$/.exec(name);
  return m ? m[1] : null;
}

/** 1=새로 복사, 0=이미 있음, -1=보관함에 없음. 그 밖의 오류는 멈춰서 구글이 메일로 알리게 함 */
function copy(folder, have, tag, name) {
  if (have[name]) return 0;
  const r = UrlFetchApp.fetch(BASE + tag + '/' + name, { muteHttpExceptions: true });
  const code = r.getResponseCode();
  if (code === 404) return -1;
  if (code !== 200) throw new Error(name + ' 받기 실패: ' + code);
  have[name] = folder.createFile(r.getBlob().setName(name));
  return 1;
}

function dayList(from, to) {
  const out = [];
  for (let t = Date.parse(from + 'T00:00:00Z'); t <= Date.parse(to + 'T00:00:00Z'); t += 86400000) {
    out.push(new Date(t).toISOString().slice(0, 10));
  }
  return out;
}
