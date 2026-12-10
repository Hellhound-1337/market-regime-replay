import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import test from 'node:test';
const script=fs.readFileSync(new URL('../forge_local_series.js',import.meta.url),'utf8');
const data=(s)=>({size:Buffer.byteLength(s),arrayBuffer:async()=>new TextEncoder().encode(s).buffer});
const dom=(ids)=>{
    const map=Object.fromEntries(ids.map(id=>[id,{value:'',textContent:'',files:[],handlers:{},addEventListener(k,h){this.handlers[k]=h;}}]));
    vm.runInNewContext(script,{document:{querySelector:id=>map[id.slice(1)]??null,getElementById:id=>map[id]??null},TextDecoder});
    return map;
};
test('Policy page without generic controls reads both authorized local selections',async()=>{
    const m=dom(['policy-file','policy-manifest','policy-file-status','vintage-file','vintage-csv','vintage-file-status']);
    m['policy-file'].files=[data('{"result_sha256":"example"}')];
    await m['policy-file'].handlers.change();
    assert.equal(m['policy-manifest'].value,'{"result_sha256":"example"}');
    assert.match(m['policy-file-status'].textContent,/Receipt loaded/);
    m['vintage-file'].files=[data('observation_date,DFF_20200219')];
    await m['vintage-file'].handlers.change();
    assert.equal(m['vintage-csv'].value,'observation_date,DFF_20200219');
    assert.match(m['vintage-file-status'].textContent,/permission still required/);
});
test('Main page retains local operator import',async()=>{
    const m=dom(['source','file','csv','load-state']);
    m.file.files=[data('date,value,breadth,stress')];
    await m.file.handlers.change();
    assert.equal(m.source.value,'operator');
    assert.equal(m.csv.value,'date,value,breadth,stress');
});
test('Other views may omit all inputs',()=>assert.doesNotThrow(()=>dom([])));
