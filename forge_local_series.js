"use strict";
const choices=document.querySelector("#source");
const csv=document.querySelector("#csv");
const el=document.querySelector("#file");
const learned=document.querySelector("#load-state");
function set(k,v){document.getElementById(k).value=v;}
if(choices)choices.addEventListener("change",()=>{
 if(choices.value==="treasury"){set("asof","2020-04-30");set("calibration","35");set("window","8");set("gap","5");set("measure","yield_pct");}
 if(choices.value==="fictional"){set("asof","2023-12-07");set("calibration","120");set("window","12");set("gap","4");set("measure","level");}
});
let count=0;
if(el&&csv&&choices&&learned)el.addEventListener("change",async()=>{
 const token=++count,f=el.files[0];if(!f)return;
 if(f.size>200000){learned.textContent="File exceeds size limit. Prior input kept.";return;}
 try{const v=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer());if(token!==count)return;
 csv.value=v;choices.value="operator";learned.textContent="CSV loaded locally. Confirm its measure and dates before running.";}
 catch(_){if(token===count)learned.textContent="File is not valid UTF-8. Prior input kept.";}
});

const vintageFile=document.querySelector("#vintage-file");
const vintageText=document.querySelector("#vintage-csv");
const vintageStatus=document.querySelector("#vintage-file-status");
let vintageLoad=0;
if(vintageFile&&vintageText&&vintageStatus)vintageFile.addEventListener("change",async ()=>{
  const id=++vintageLoad, file=vintageFile.files[0];if(!file)return;
  if(file.size>24000){vintageStatus.textContent="Vintage exceeds 24,000 bytes; previous input unchanged.";return;}
  try{
    const txt=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());if(vintageLoad!==id)return;
    vintageText.value=txt;vintageStatus.textContent="Vintage CSV loaded locally; permission still required.";
  }catch(_){if(vintageLoad===id)vintageStatus.textContent="Invalid local CSV bytes; previous input unchanged.";}
});
const policyFile=document.querySelector("#policy-file");
const policyText=document.querySelector("#policy-manifest");
const policyStatus=document.querySelector("#policy-file-status");
let policyLoad=0;
if(policyFile&&policyText&&policyStatus)policyFile.addEventListener("change",async ()=>{
  const id=++policyLoad,file=policyFile.files[0];if(!file)return;
  if(file.size>8000){policyStatus.textContent="Receipt exceeds 8,000 bytes; no previous data was replaced.";return;}
  try{
    const v=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());if(id!==policyLoad)return;
    policyText.value=v;policyStatus.textContent="Receipt loaded; choose Reopen exact policy replay.";
  }catch(_){if(id===policyLoad)policyStatus.textContent="Receipt could not be read; no previous data was replaced.";}
});
