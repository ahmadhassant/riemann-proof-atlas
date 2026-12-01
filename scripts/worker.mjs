import { assets, proof, revision, mapVersion } from './assets.js';

const kinds = new Set(['map', 'proof', 'gap', 'resolution', 'audit']);
const nodes = new Map(proof.map(node => [node.id, node]));
const prefix = revision + '/' + mapVersion + '/';

export function coverage(records) {
  const resolved = new Set(records.filter(r => r.kind === 'resolution').map(r => r.target));
  const gaps = records.filter(r => r.kind === 'gap' && !resolved.has(r.id));
  const reviewed = (kind, id) => records.some(r => r.kind === kind && r.node === id);
  const top = proof.filter(n => n.round === 1);
  const pendingMap = top.filter(n => !reviewed('map', n.id)).map(n => n.id);
  const pendingProof = proof.filter(n => !reviewed('proof', n.id)).map(n => n.id);
  const unmapped = proof.filter(n => n.mappingPending).map(n => n.id);
  const mapDone = !pendingMap.length;
  const proofDone = mapDone && !pendingProof.length && !unmapped.length && !gaps.length;
  return { pendingMap, pendingProof, unmapped, gaps,
    rounds: [mapDone ? 'complete' : 'in progress', proofDone ? 'complete' : mapDone ? 'in progress' : 'waiting', proofDone ? reviewed('audit','rh') ? 'complete' : 'ready' : 'waiting'] };
}

async function list(bucket) {
  const records = [];
  let cursor;
  do {
    const page = await bucket.list({prefix, cursor});
    const items = await Promise.all(page.objects.map(({key}) => bucket.get(key)));
    records.push(...await Promise.all(items.filter(Boolean).map(item => item.json())));
    cursor = page.truncated ? page.cursor : undefined;
  } while (cursor);
  return records.sort((a,b) => a.created.localeCompare(b.created) || a.id.localeCompare(b.id));
}

const response = (data, status = 200) => Response.json(data, {status, headers: {'cache-control':'no-store'}});

async function submit(request, bucket) {
  const reader = request.body?.getReader();
  if (!reader) return response({error:'Review body required.'}, 400);
  const decoder = new TextDecoder();
  let size = 0, raw = '';
  while (true) {
    const {done, value} = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > 40000) {
      await reader.cancel();
      return response({error:'Review is too large.'}, 413);
    }
    raw += decoder.decode(value,{stream:true});
  }
  let input;
  try { input = JSON.parse(raw + decoder.decode()); }
  catch { return response({error:'Invalid JSON.'}, 400); }
  const {node, kind, target} = input ?? {};
  const reviewer = typeof input?.reviewer === 'string' ? input.reviewer.trim() : '';
  const notes = typeof input?.notes === 'string' ? input.notes.trim() : '';
  if (!nodes.has(node) || !kinds.has(kind) || !reviewer || reviewer.length > 100 || !notes || notes.length > 8000 ||
      (kind === 'map' && nodes.get(node).round !== 1) || (kind === 'audit' && node !== 'rh'))
    return response({error:'Choose a valid task and enter a name and evidence.'}, 400);
  if (kind === 'resolution') {
    const gap = typeof target === 'string' && /^[a-f0-9]{64}$/.test(target) ? await bucket.get(prefix + target) : null;
    const item = await gap?.json();
    if (item?.kind !== 'gap' || item.node !== node) return response({error:'Select an open gap on this step.'}, 400);
  }
  if (kind === 'audit' && !['ready','complete'].includes(coverage(await list(bucket)).rounds[2]))
    return response({error:'The final audit is gated by complete prerequisite coverage.'}, 409);
  const record = {revision,mapVersion,node,kind,reviewer,notes,target:kind === 'resolution' ? target : null};
  const digest = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify({...record,reviewer:reviewer.toLowerCase()})));
  record.id = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2,'0')).join('');
  record.created = new Date().toISOString();
  const result = await bucket.put(prefix + record.id, JSON.stringify(record), {onlyIf:{etagDoesNotMatch:'*'}});
  return response({id:record.id,duplicate:result === null}, result === null ? 200 : 201);
}

export default { async fetch(request, env) {
  const url = new URL(request.url);
  try {
    if (url.pathname === '/api/reviews' || url.pathname === '/api/export') {
      if (request.method === 'POST' && url.pathname === '/api/reviews') {
        if (request.headers.get('origin') !== url.origin || !request.headers.get('content-type')?.startsWith('application/json')) return response({error:'Submit reviews from this site.'},403);
        return await submit(request, env.BUCKET);
      }
      if (request.method !== 'GET') return response({error:'Method not allowed.'},405);
      const records = await list(env.BUCKET);
      const data = {revision,mapVersion,records,coverage:coverage(records)};
      if (url.pathname === '/api/export') return new Response(JSON.stringify(data,null,2),{headers:{'content-type':'application/json','content-disposition':'attachment; filename="riemann-reviews.json"','cache-control':'no-store'}});
      return response(data);
    }
    const asset = Object.hasOwn(assets,url.pathname) && assets[url.pathname];
    return asset ? new Response(asset.body,{headers:{'content-type':asset.type}}) : new Response('Page not found',{status:404});
  } catch {
    return response({error:'Shared review storage is unavailable. Please try again.'},503);
  }
}};