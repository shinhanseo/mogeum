import assert from 'node:assert/strict';
import test from 'node:test';
import {createServer} from 'node:http';
import {once} from 'node:events';
import {createClient} from '@supabase/supabase-js';
import {tastingRepository} from '../src/features/tasting/repository';
import {newTastingDraft} from '../src/features/tasting/draft';

async function fixture(mode: 'committed' | 'not-sent' | 'conflict' | 'foreign-receipt' | 'changed-payload' | 'validation' | 'forbidden') {
  const posts: Record<string, unknown>[] = [];
  let reads = 0;
  const server = createServer((req, res) => {
    let body = '';
    req.on('data', chunk => body += chunk);
    req.on('end', () => {
      res.setHeader('content-type', 'application/json');
      if (req.method === 'POST') {
        const payload = JSON.parse(body); posts.push(payload);
        if (['conflict','validation','forbidden'].includes(mode)) { res.writeHead(mode === 'conflict' ? 409 : mode === 'validation' ? 400 : 403); res.end(JSON.stringify({code:mode === 'conflict' ? '40001' : mode === 'validation' ? '23514' : '42501',message:'Rejected'})); return; }
        if (posts.length === 1) { req.socket.destroy(); return; }
        res.end(JSON.stringify({recordId:'qa-record',revision:3,replayed:false}));
      } else {
        reads++;
        const p = posts[0];
        const payload = {note:p.p_note,edited:p.p_edited,answers:p.p_answers,catalog:p.p_catalog_version,mode:p.p_mode};
        res.end(JSON.stringify(mode === 'not-sent' ? null : {
          last_operation_id: mode === 'foreign-receipt' ? 'other-operation' : p.p_operation_id,
          last_save_payload: mode === 'changed-payload' ? {...payload,note:'other note'} : payload,
          record: {revision:2},
        }));
      }
    });
  });
  server.listen(0,'127.0.0.1'); await once(server,'listening');
  const address = server.address(); if (!address || typeof address === 'string') throw Error();
  const client = createClient(`http://127.0.0.1:${address.port}`,'qa-key',{auth:{persistSession:false,autoRefreshToken:false}});
  return {repository:tastingRepository(client,2000),posts,reads:()=>reads,close:()=>{server.closeAllConnections();server.close();}};
}
const draft = newTastingDraft('qa-owner','qa-record','beer','light');
test('lost success response resolves from exact saved receipt without another POST', async()=>{
  const f=await fixture('committed');
  try {const result=await f.repository.save(draft,'operation',1,'내 노트',true);assert.equal(result.replayed,true);assert.equal(result.revision,2);assert.equal(f.posts.length,1);assert.equal(f.reads(),1);} finally {f.close();}
});
for (const mode of ['not-sent','foreign-receipt','changed-payload'] as const) {
  test(`${mode}: no false success; one automatic retry uses the frozen payload and operation`,async()=>{
    const f=await fixture(mode);
    try {const result=await f.repository.save(draft,'operation',1,'내 노트',true);assert.equal(result.revision,3);assert.equal(f.posts.length,2);assert.deepEqual(f.posts[0],f.posts[1]);} finally {f.close();}
  });
}
test('revision conflict is surfaced immediately without retry or receipt fallback',async()=>{
  const f=await fixture('conflict');
  try {await assert.rejects(f.repository.save(draft,'operation',1,'내 노트',true));assert.equal(f.posts.length,1);assert.equal(f.reads(),0);} finally {f.close();}
});

for (const mode of ['validation', 'forbidden'] as const) {
  test(`${mode}: deterministic failures never retry`, async () => {
    const f = await fixture(mode);
    try { await assert.rejects(f.repository.save(draft,'operation',1,'내 노트',true)); assert.equal(f.posts.length,1); assert.equal(f.reads(),0); } finally { f.close(); }
  });
}
