/** Regression checks for the extension's message and review lifecycles.
 * Uses Node's built-in runner and small API/DOM doubles; no browser build
 * dependencies. Real Chrome interaction is recorded in docs/VALIDATION.md.
 */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '../..');
const source = (file) => fs.readFileSync(path.join(root, 'extension', file), 'utf8');
const flush = () => new Promise(setImmediate);

test('worker isolates tab summaries and removes closed-tab state', async () => {
  const saved = {};
  let receive, removed;
  vm.runInNewContext(source('background/service_worker.js'), {
    chrome: {
      runtime: { onMessage: { addListener: (fn) => { receive = fn; } } },
      tabs: { onRemoved: { addListener: (fn) => { removed = fn; } } },
      storage: { local: {
        set: async (data) => Object.assign(saved, data),
        remove: async (key) => { delete saved[key]; },
      } },
    },
  });
  for (const [id, flagged] of [[7,17],[8,0]]) {
    await new Promise((done) => receive({ type:'uhd:summary', summary:{flagged} }, {tab:{id}}, done));
  }
  assert.equal(saved['uhd:summary:7'].flagged,17);
  assert.equal(saved['uhd:summary:8'].flagged,0);
  removed(7);
  assert.equal(saved['uhd:summary:7'],undefined);
  assert.equal(saved['uhd:summary:8'].flagged,0);
});

test('worker fails open on transport errors and reports review errors', async () => {
  let receive;
  const env = {
    chrome: {
      runtime: { onMessage:{addListener:(fn)=>{receive=fn;}} },
      tabs: {onRemoved:{addListener(){}}},
      storage: {sync:{get:async()=>({serverUrl:'http://127.0.0.1:8000'})}},
    }, AbortController, setTimeout, clearTimeout,
    fetch: async()=>{throw new Error('offline');},
  };
  vm.createContext(env);
  vm.runInContext(source('background/service_worker.js'),env);
  const scan = await new Promise(done=>receive({type:'uhd:analyze',texts:['paypal.com']},{},done));
  assert.equal(scan.offline,true);
  env.fetch=async()=>({ok:false,status:503,json:async()=>({detail:'Configured test failure'})});
  const review=await new Promise(done=>receive({type:'uhd:llm-review',request:{text:'paypal.com'}},{},done));
  assert.equal(review.error,'Configured test failure');
});

test('popup reads the active tab and refreshes after summary changes', async()=>{
  const elements = new Map(); let changed; let active=7;
  const element=(id)=>{
    if(!elements.has(id))elements.set(id,{textContent:'',className:'',style:{},addEventListener(){}});
    return elements.get(id);
  };
  vm.runInNewContext(source('popup/popup.js'),{
    document:{getElementById:element}, setTimeout,
    chrome:{
      runtime:{sendMessage:async()=>({online:true})},
      tabs:{query:async()=>[{id:active}],sendMessage:async()=>{}},
      storage:{
        local:{get:async(key)=>({[key]:active===7?{flagged:17,highest:'high'}:{flagged:0,highest:'low'}})},
        sync:{get:(_defaults,callback)=>callback({enabled:true})},
        onChanged:{addListener:(fn)=>{changed=fn;}},
      },
    },
  });
  await flush();
  assert.equal(element('flagged-count').textContent,17);
  active=8; changed({},'local'); await flush();
  assert.equal(element('flagged-count').textContent,0);
  assert.equal(element('highest-risk').textContent,'low');
});

test('review survives its replaced button event and is cached on reopen',async()=>{
  const ids=new Map(), events={}; let resolveReview; let reviewCalls=0;
  class Element {
    constructor(tag){this.tag=tag;this.children=[];this.style={};this.attrs={};this.listeners={};this._text='';this.offsetHeight=160;}
    set textContent(value){for(const c of this.children)c.parent=null;this.children=[];this._text=value;}
    get textContent(){return this._text+this.children.map(c=>c.textContent).join('');}
    appendChild(child){this.children.push(child);child.parent=this;if(child.id)ids.set(child.id,child);return child;}
    addEventListener(name,fn){this.listeners[name]=fn;}
    setAttribute(name,value){this.attrs[name]=value;}
    removeAttribute(name){delete this.attrs[name];}
    closest(){return this.attrs['data-uhd-risk']?this:null;}
    contains(child){for(let p=child;p;p=p.parent)if(p===this)return true;return false;}
    getBoundingClientRect(){return {left:20,top:50,bottom:70};}
  }
  const node=new Element('span');
  const document={
    documentElement:new Element('html'),title:'Test page',
    getElementById:(id)=>ids.get(id),
    createElement:(tag)=>new Element(tag),
    createTextNode:(value)=>{const x=new Element('#text');x.textContent=value;return x;},
    querySelectorAll:()=>node.attrs['data-uhd-risk']?[node]:[],
    addEventListener:(name,fn)=>{events[name]=fn;},
  };
  const window={innerHeight:900,innerWidth:1200,location:{href:'http://127.0.0.1:8080/test'}};
  vm.runInNewContext(source('content/highlighter.js'),{
    document,window,setTimeout,clearTimeout,
    chrome:{runtime:{sendMessage:(message)=>{
      if(message.type==='uhd:llm-review'){
        reviewCalls++;return new Promise(resolve=>{resolveReview=resolve;});
      }
      return Promise.resolve({ok:true});
    }}},
  });
  const result={text:'pаypal.com',normalized:'pаypal.com',risk:'high',findings:[],variants:[],matched_trusted_name:'paypal.com'};
  window.UhdHighlighter.apply([{node,kind:'username'}],[result],'medium');
  events.mouseover({target:node});
  const card=ids.get('uhd-warning-card');
  const find=(e,css)=>e.className===css?e:e.children.map(c=>find(c,css)).find(Boolean);
  const actions=find(card,'uhd-card-actions'); const button=find(card,'uhd-ask-btn');
  button.listeners.click();
  assert.equal(button.parent,null); // handler replaces the clicked button
  events.click({target:button,composedPath:()=>[button,actions,card,document]});
  assert.equal(card.style.display,'block');
  resolveReview({dangerous:true,explanation:'A look-alike domain.'});await flush();
  assert.match(card.textContent,/DANGEROUS/);
  events.keydown({key:'Escape'}); assert.equal(card.style.display,'none');
  events.mouseover({target:node});
  assert.match(card.textContent,/DANGEROUS/);
  assert.equal(reviewCalls,1);
});
