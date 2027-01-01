"use strict";
const $ = id => document.getElementById(id);
const fields = {category:"Категория",article:"Артикул",date:"Дата",nm_id:"Артикул WB",
  srid:"Srid",operation:"Обоснование",brand:"Бренд",warehouse:"Склад"};
const labels = {sale:"К перечислению · продажи",return:"К перечислению · возвраты",
  delivery:"Логистика",storage:"Хранение",deduction:"Удержания",acceptance:"Приёмка",
  penalty:"Штрафы",adjustment:"Корректировка ВВ",payout_fee:"Досрочный вывод",
  compensation:"Компенсация скидки",loyalty_fee:"Участие в программе лояльности",
  cashback:"Баллы программы лояльности",no_amount:"Без движения средств"};
let net;
function micros(value) {
  const [whole,decimal=""]=value.replace(/^[-+]/,"").split(".");
  return BigInt(whole+decimal.padEnd(6,"0"))*(value.startsWith("-")?-1n:1n);
}
function compare() {
  const output=$("delta");
  output.className="";
  const s=$("expected").value.trim().replace("−","-").replace(",",".");
  if(!s) {output.textContent="Сумма для сверки необязательна";return;}
  if(!/^[+-]?(?:\d+|\d{1,3}(?:[ \u00a0\u202f]\d{3})+)(?:\.\d{1,6})?$/.test(s)) {
    output.textContent="Введите сумму в рублях, например 3 939,00";return;
  }
  const delta=micros(net)-micros(s.replace(/\s/g,""));
  output.className=delta===0n?"equal":"different";
  const value=(delta<0n?-delta:delta).toString().padStart(7,"0");
  const fraction=value.slice(-6).replace(/0+$/,"").padEnd(2,"0");
  output.textContent=delta===0n?"✓ Суммы совпадают":
    "В файле "+(delta>0n?"больше":"меньше")+" на "+money(value.slice(0,-6)+"."+fraction)+" ₽";
}
$("expected").oninput=compare;
const limit = 25;
let worker, timer, current, page, file;

function money(amount) {
  const [whole, fraction] = amount.split(".");
  return whole.replace("-","−").replace(/\B(?=(\d{3})+(?!\d))/g,"\u00a0")+","+fraction;
}

function busy(value) {
  $("save").disabled = $("by").disabled = value;
  clearTimeout(timer);
  if (value) timer = setTimeout(() => fail("timeout"), 90000);
}
function status(message="", error=false) {
  $("status").textContent=message;
  $("status").hidden=!message;
  $("status").classList.toggle("error",error);
}
function stop() {
  worker?.terminate();
  worker=null;
  busy(false);
}
function showSummary(data) {
  $("count").textContent="Строк: "+data.source_rows.toLocaleString("ru")+" · Операций: "+data.rows.toLocaleString("ru");
  net=data.total;
  $("expected").value="";
  compare();
  $("missing").hidden=!data.missing.length;
  $("missing").textContent="Расчёт по доступным столбцам. Отсутствуют: "+data.missing.map(k=>labels[k]).join(", ")+". Сверьте итог с кабинетом.";
  $("total").textContent=money(data.total)+" ₽";
  $("plus").textContent=money(data.credits)+" ₽";
  $("minus").textContent=money(data.debits)+" ₽";
  $("match").textContent=data.checked?"✓ Итог файла совпадает":"Сверьте с суммой в кабинете";
}
function render() {
  const {field,groups}=current;
  const demoArticle=!file && field==="article";
  $("story").hidden=!demoArticle;
  $("see-example").hidden=Boolean(file) || demoArticle;
  $("after-file").hidden=!file;
  $("groups").replaceChildren();
  $("key").textContent=fields[field];
  const start=page*limit, end=Math.min(start+limit,groups.length);
  for (const item of groups.slice(start,end)) {
    const row=$("groups").insertRow();
    const key=field==="category"?labels[item[field]]:item[field];
    if(demoArticle && key==="CUP-02") row.className="returned";
    row.insertCell().textContent=key || "Без значения";
    row.insertCell().textContent=item.count;
    for(const k of ["credits","debits","total"]) {
      const value=item[k], cell=row.insertCell();
      cell.textContent=money(value);
      if(k==="total" && value!=="0.00") cell.className=value.startsWith("-")?"negative":"positive";
    }
  }
  $("pages").hidden=groups.length<=limit;
  $("range").textContent=(start+1)+"–"+end+" из "+groups.length;
  $("prev").disabled=!page;
  $("next").disabled=end===groups.length;
}
function showTable(data) {
  busy(false);
  current=data;
  page=0;
  render();
  $("result").hidden=false;
  status();
}
function reset() {
  stop();
  file=null;
  $("file").value=$("sheet").value="";
  $("source").textContent="Пример отчёта";
  $("reset").hidden=$("sheets").hidden=true;
  $("by").value="category";
  showSummary(example.summary);
  showTable(example.category);
}
function fail(reason) {
  stop();
  $("result").hidden=true;
  let msg="Не удалось открыть файл. Проверьте формат и целостность отчёта.";
  if(reason==="runtime") msg="Не удалось запустить парсер. Проверьте подключение и обновите страницу или используйте версию для Python.";
  if(reason==="timeout") msg="Превышено время обработки. Попробуйте файл за более короткий период.";
  if(reason.includes("header")) msg="Проверьте шапку в первых 30 строках. Нужна детализация с датой продажи, типом документа, обоснованием и суммой к перечислению.";
  if(reason.includes("total mismatch")) msg="Сумма строк не совпадает с итогом файла. Проверьте пропущенные операции и фильтры.";
  if(reason.includes("archive") || reason.includes("too large")) msg="Для этого отчёта нужна версия для Python. Лимит браузера — 80 000 строк и 96 МБ после распаковки.";
  if(reason.includes("multiple") || reason.includes("sheet")) {
    $("sheets").hidden=false;
    msg="Укажите точное название листа с детализацией.";
  }
  const line=reason.match(/^row (\d+)/);
  if(line) msg="Строка "+line[1]+". Проверьте значения и количество столбцов.";
  if(reason!=="runtime" && reason!=="timeout") msg+=" "+reason;
  status(msg,true);
}
async function openFile(input,sheet="") {
  if(!input) return;
  stop();
  file=input;
  $("see-example").hidden=true;
  current=null;
  $("file").value="";
  $("sheets").hidden=$("result").hidden=true;
  $("reset").hidden=false;
  $("source").textContent=file.name;
  $("count").textContent="";
  if(!/\.(csv|xlsx)$/i.test(file.name) || file.size>12*1024*1024) {
    status("Выберите файл XLSX или CSV размером до 12 МБ.",true);
    return;
  }
  busy(true);
  status("Запускаем Python в браузере. В первый раз потребуется загрузить около 13 МБ.");
  try {
    const task=worker=new Worker("./worker.js",{type:"module"});
    task.onerror=()=>{if(task===worker) fail("runtime");};
    task.onmessage=({data})=>{
      if(task!==worker) return;
      if(data.error) fail(data.error);
      if(data.summary) showSummary(data.summary);
      if(data.table) showTable(data.table);
    };
    const buffer=await input.arrayBuffer();
    if(task===worker) task.postMessage({buffer,field:$("by").value,sheet,xlsx:/\.xlsx$/i.test(input.name)},[buffer]);
  } catch { if(file===input) fail("runtime"); }
}
$("choose").onclick=()=>$("file").click();
$("file").onchange=()=>openFile($("file").files[0]);
$("reset").onclick=reset;
$("retry").onclick=()=>openFile(file,$("sheet").value);
$("by").onchange=()=>{
  const field=$("by").value;
  if(!worker) return showTable(example[field]);
  busy(true);
  status("Группируем операции…");
  worker.postMessage({field});
};
$("prev").onclick=()=>{page--;render();};
$("next").onclick=()=>{page++;render();};
$("save").onclick=()=>{
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob(["\ufeff",current.csv],{type:"text/csv;charset=utf-8"}));
  link.download="wildberries-"+current.field+".csv";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),3000);
};
window.addEventListener("dragover",e=>e.preventDefault());
window.addEventListener("drop",e=>e.preventDefault());
$("drop").ondragover=()=>$("drop").classList.add("active");
$("drop").ondragleave=()=>$("drop").classList.remove("active");
$("drop").ondrop=e=>{
  $("drop").classList.remove("active");
  openFile(e.dataTransfer.files[0]);
};
function showExample() {
  if(file || location.hash!=="#example") return;
  $("by").value="article";
  showTable(example.article);
  $("example").scrollIntoView();
}
$("see-example").onclick=showExample;
window.addEventListener("hashchange",showExample);
$("copy-example").onclick=async()=>{
  const button=$("copy-example");
  const link=$("public-example");
  try {
    // This link is fixed in the HTML. Never copy the visitor's URL or report data.
    await navigator.clipboard.writeText(link.href);
    button.textContent="Ссылка скопирована";
    setTimeout(()=>{button.textContent="Скопировать ссылку на пример";},2500);
  } catch {
    button.hidden=true;
    link.hidden=false;
    link.focus();
  }
};
window.addEventListener("pagehide",reset);
reset();
showExample();
