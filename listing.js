/* Collection and brand pages: every watch in the list, a sort box, "Show more". Data: <script type="application/json" id="wc-data">.
   Row = [path, name, brand, brandSlug, image, priceText, priceUSD|null, soldOut, size, thick, sizeText, thickText, l2lText, movement, score, shortName] */
(function(){
var d=document.getElementById("wc-data"),g=document.getElementById("wc-grid");if(!d||!g)return;
var R;try{R=JSON.parse(d.textContent)}catch(e){return}
var PAGE=matchMedia("(max-width:760px)").matches?12:24,show=PAGE;
var short=g.hasAttribute("data-short");
var esc=function(s){return String(s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})};
var rnd=R.map(function(){return Math.random()});
var idx=R.map(function(_,i){return i});
var num=function(v){return v==null?null:v};
var cmpNum=function(k,dir){return function(a,b){var x=num(R[a][k]),y=num(R[b][k]);if(x==null&&y==null)return 0;if(x==null)return 1;if(y==null)return-1;return dir*(x-y)}};
var SORTS={
 rnd:["Random",function(a,b){return(R[a][7]-R[b][7])||((R[b][4]?1:0)-(R[a][4]?1:0))||(rnd[a]-rnd[b])}],
 pa:["Price: low to high",function(a,b){return cmpNum(6,1)(a,b)||rnd[a]-rnd[b]}],
 pd:["Price: high to low",function(a,b){return cmpNum(6,-1)(a,b)||rnd[a]-rnd[b]}],
 sa:["Case size: small to large",cmpNum(8,1)],
 sd:["Case size: large to small",cmpNum(8,-1)],
 ta:["Thickness: thinnest first",cmpNum(9,1)],
 td:["Thickness: thickest first",cmpNum(9,-1)],
 av:["Available first",function(a,b){return(R[a][7]-R[b][7])||(rnd[a]-rnd[b])}],
 cs:["Most complete specs",function(a,b){return(R[b][14]-R[a][14])||(rnd[a]-rnd[b])}],
 nm:["Name: A to Z",function(a,b){return R[a][1].localeCompare(R[b][1],undefined,{numeric:true})}],
 br:["Brand: A to Z",function(a,b){return R[a][2].localeCompare(R[b][2])||R[a][1].localeCompare(R[b][1],undefined,{numeric:true})}]
};
var bar=document.createElement("div");bar.className="listbar";
var sel=document.createElement("select");sel.setAttribute("aria-label","Sort watches");
Object.keys(SORTS).forEach(function(k){var o=document.createElement("option");o.value=k;o.textContent="Sort: "+SORTS[k][0];sel.appendChild(o)});
var cnt=document.createElement("span");cnt.className="listcount";
bar.appendChild(cnt);bar.appendChild(sel);g.parentNode.insertBefore(bar,g);
var more=document.createElement("button");more.type="button";more.className="fbtn listmore";g.parentNode.insertBefore(more,g.nextSibling);
function card(r,i){var specs=[["Diameter",r[10]],["Thickness",r[11]],["Lug to lug",r[12]],["Movement",r[13]]].filter(function(s){return s[1]});
 return '<article class="card"><a class="pic" href="'+esc(r[0])+'" tabindex="-1" aria-hidden="true">'+(r[4]?'<img src="'+esc(r[4])+'" alt="'+esc(r[2]+" "+r[1])+'" width="220" height="160" decoding="async"'+(i<4?'':' loading="lazy"')+'>':'<img class="nopic" src="/favicon.svg" alt="No picture yet" width="110" height="110">')+'</a><div class="bd"><div class="br"><a href="/brands/'+esc(r[3])+'/">'+esc(r[2])+'</a></div>'
 +'<a class="nm" href="'+esc(r[0])+'" title="'+esc(r[1])+'">'+esc(short&&r[15]?r[15]:r[1])+'</a>'
 +(r[5]||r[7]?'<div class="price">'+esc(r[5])+(r[7]?' <span class="soldout">Sold out</span>':"")+'</div>':"")
 +'<dl class="sp">'+specs.map(function(s){return"<dt>"+s[0]+"</dt><dd>"+esc(s[1])+"</dd>"}).join("")+"</dl></div></article>"}
function draw(){idx.sort(SORTS[sel.value][1]);var n=Math.min(show,idx.length);
 g.innerHTML=idx.slice(0,n).map(function(i,k){return card(R[i],k)}).join("");
 cnt.textContent=n+" of "+idx.length.toLocaleString()+" watches";
 more.hidden=n>=idx.length;more.textContent="Show "+Math.min(PAGE,idx.length-n)+" more"}
sel.onchange=function(){show=PAGE;draw()};
more.onclick=function(){show+=PAGE;draw()};
draw();
})();
