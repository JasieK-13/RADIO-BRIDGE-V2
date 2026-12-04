const assert = require("node:assert/strict");
const path = require("node:path");
const test = require("node:test");

const browserPath = process.env.RADIO_BRIDGE_TEST_BROWSER;
const assets = path.join(__dirname,"../src/radio_bridge/web/static");

test("operational map corrections in Leaflet and SVG", {
  skip: browserPath ? false : "Set RADIO_BRIDGE_TEST_BROWSER and make playwright-core and Leaflet 1.9.4 available"
}, async () => {
  const {chromium} = require("playwright-core");
  const leaflet = path.dirname(require.resolve("leaflet/dist/leaflet.js"));
  const browser = await chromium.launch({executablePath:browserPath,headless:true,args:["--disable-background-networking"]});
  const stamp = offset => new Date(Date.now() + offset).toISOString();
  const local = {id:"LOCAL-demo",name:"Control Desk",source:"manual",latitude:52,longitude:-1.1};
  const manual = {id:"STN-demo",name:"Workshop",source:"manual",latitude:52.2,longitude:-1};
  const shared = {id:"LOCAL-peer",name:"North Desk",source:"shared",latitude:52.13,longitude:-1.03,
    accuracy_m:3000,updated_at:stamp(-30000)};
  const peer = {id:"PR-one",remote_id:shared.id,name:shared.name,verified:true,enabled:true,
    status:"connected",link:"direct",since:stamp(-60000)};
  const link = other => ({from:local.id,to:other.id,path:[
    [local.latitude,local.longitude],[other.latitude,other.longitude]
  ]});
  const snapshot = () => ({
    station:{id:local.id,name:local.name},mode:"simulation",settings:{stationName:local.name},
    receiver:{state:"Idle",backend:"synthetic"},transmitter:{state:"Disabled",enabled:false},
    network:{state:"Listening",port:25866,bind:"127.0.0.1",peers:[{...peer}],shared_stations:[{...shared}],via:[]},
    stations:[local,manual,shared],links:[link(manual),link(shared)],messages:[],outbox:[],positions:[],events:[]
  });
  try{
    for(const fallback of [false,true]){
      const context = await browser.newContext({viewport:fallback ?
        {width:390,height:844} : {width:1440,height:960}});
      try{
        const state = snapshot();
        const page = await context.newPage(), errors = [];
        page.setDefaultTimeout(10000);
        page.on("pageerror",error=>errors.push(String(error)));
        await page.route("**/*", route=>{
          const url = new URL(route.request().url());
          const file = path.basename(url.pathname);
          if(url.hostname==="unpkg.com"){
            return !fallback && ["leaflet.css","leaflet.js"].includes(file) ?
              route.fulfill({path:path.join(leaflet,file)}) : route.abort();
          }
          if(url.hostname==="tile.openstreetmap.org")return route.fulfill({contentType:"image/svg+xml",
            body:'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><rect width="256" height="256" fill="#ecefe6"/></svg>'});
          if(url.hostname!=="map.test")return route.abort();
          if(url.pathname==="/api/v1/status")return route.fulfill({json:state});
          return route.fulfill({path:path.join(assets,file||"index.html")});
        });
        await page.goto("http://map.test/");
        const area = page.locator(".rb-network-area");
        await area.waitFor();
        const direct = page.locator(".rb-map-direct"), reference = page.locator(".rb-map-reference");
        await direct.waitFor();
        assert.equal(await direct.evaluate(el=>getComputedStyle(el).strokeDasharray),"none");
        assert.notEqual(await reference.evaluate(el=>getComputedStyle(el).strokeDasharray),"none");

        if(fallback){
          for(const viewport of [{width:390,height:844},{width:420,height:860},{width:690,height:380}]){
            await page.setViewportSize(viewport);
            const drawing = await page.locator(".map-fallback svg").boundingBox();
            assert.ok(drawing.height>=180, JSON.stringify({viewport,drawing}));
          }
        }else{
          assert.ok((await page.locator("#rb-map").boundingBox()).height>=250);
        }

        await page.getByRole("button",{name:"Network Monitor"}).click();
        const monitor=page.getByRole("dialog",{name:"Network Monitor"});
        state.network.peers[0].since=stamp(-10000);
        state.network.peers[0].last_seen_at=stamp(-20000);
        await monitor.getByText("LOCAL-peer · connected · position unavailable",{exact:true}).waitFor();
        await area.waitFor({state:"detached"});
        assert.equal(await direct.count(),0);
        state.network.shared_stations[0].updated_at=stamp(-5000);
        await area.waitFor();
        await direct.waitFor();

        state.network.peers.push({...peer,id:"PR-unverified",name:"Outdated unverified alias",verified:false,
          status:"offline",link:null});
        state.messages.push({id:101,from_id:peer.remote_id,from:"Recorded sender",text:"test message",
          time:stamp(0),transport:"peer (test)"});
        await monitor.getByText("Message received · Recorded sender").waitFor();
        assert.doesNotMatch(await monitor.locator("[data-monitor-activity]").textContent(),/Outdated unverified alias/);
        await area.waitFor({state:"detached"});
        assert.deepEqual(errors,[]);
      }finally{
        await context.close();
      }
    }
  }finally{
    await browser.close();
  }
});
