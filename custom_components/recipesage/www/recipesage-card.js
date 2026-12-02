function t(t,e,s,i){var o,r=arguments.length,n=r<3?e:null===i?i=Object.getOwnPropertyDescriptor(e,s):i;if("object"==typeof Reflect&&"function"==typeof Reflect.decorate)n=Reflect.decorate(t,e,s,i);else for(var a=t.length-1;a>=0;a--)(o=t[a])&&(n=(r<3?o(n):r>3?o(e,s,n):o(e,s))||n);return r>3&&n&&Object.defineProperty(e,s,n),n}"function"==typeof SuppressedError&&SuppressedError;const e=globalThis,s=e.ShadowRoot&&(void 0===e.ShadyCSS||e.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,i=Symbol(),o=new WeakMap;let r=class{constructor(t,e,s){if(this._$cssResult$=!0,s!==i)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o;const e=this.t;if(s&&void 0===t){const s=void 0!==e&&1===e.length;s&&(t=o.get(e)),void 0===t&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),s&&o.set(e,t))}return t}toString(){return this.cssText}};const n=(t,...e)=>{const s=1===t.length?t[0]:e.reduce((e,s,i)=>e+(t=>{if(!0===t._$cssResult$)return t.cssText;if("number"==typeof t)return t;throw Error("Value passed to 'css' function must be a 'css' function result: "+t+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+t[i+1],t[0]);return new r(s,t,i)},a=s?t=>t:t=>t instanceof CSSStyleSheet?(t=>{let e="";for(const s of t.cssRules)e+=s.cssText;return(t=>new r("string"==typeof t?t:t+"",void 0,i))(e)})(t):t,{is:l,defineProperty:c,getOwnPropertyDescriptor:d,getOwnPropertyNames:h,getOwnPropertySymbols:p,getPrototypeOf:u}=Object,g=globalThis,m=g.trustedTypes,$=m?m.emptyScript:"",y=g.reactiveElementPolyfillSupport,f=(t,e)=>t,v={toAttribute(t,e){switch(e){case Boolean:t=t?$:null;break;case Object:case Array:t=null==t?t:JSON.stringify(t)}return t},fromAttribute(t,e){let s=t;switch(e){case Boolean:s=null!==t;break;case Number:s=null===t?null:Number(t);break;case Object:case Array:try{s=JSON.parse(t)}catch(t){s=null}}return s}},b=(t,e)=>!l(t,e),_={attribute:!0,type:String,converter:v,reflect:!1,useDefault:!1,hasChanged:b};Symbol.metadata??=Symbol("metadata"),g.litPropertyMetadata??=new WeakMap;let w=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=_){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){const s=Symbol(),i=this.getPropertyDescriptor(t,s,e);void 0!==i&&c(this.prototype,t,i)}}static getPropertyDescriptor(t,e,s){const{get:i,set:o}=d(this.prototype,t)??{get(){return this[e]},set(t){this[e]=t}};return{get:i,set(e){const r=i?.call(this);o?.call(this,e),this.requestUpdate(t,r,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??_}static _$Ei(){if(this.hasOwnProperty(f("elementProperties")))return;const t=u(this);t.finalize(),void 0!==t.l&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(f("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(f("properties"))){const t=this.properties,e=[...h(t),...p(t)];for(const s of e)this.createProperty(s,t[s])}const t=this[Symbol.metadata];if(null!==t){const e=litPropertyMetadata.get(t);if(void 0!==e)for(const[t,s]of e)this.elementProperties.set(t,s)}this._$Eh=new Map;for(const[t,e]of this.elementProperties){const s=this._$Eu(t,e);void 0!==s&&this._$Eh.set(s,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){const e=[];if(Array.isArray(t)){const s=new Set(t.flat(1/0).reverse());for(const t of s)e.unshift(a(t))}else void 0!==t&&e.push(a(t));return e}static _$Eu(t,e){const s=e.attribute;return!1===s?void 0:"string"==typeof s?s:"string"==typeof t?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),void 0!==this.renderRoot&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){const t=new Map,e=this.constructor.elementProperties;for(const s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){const t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return((t,i)=>{if(s)t.adoptedStyleSheets=i.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(const s of i){const i=document.createElement("style"),o=e.litNonce;void 0!==o&&i.setAttribute("nonce",o),i.textContent=s.cssText,t.appendChild(i)}})(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){const s=this.constructor.elementProperties.get(t),i=this.constructor._$Eu(t,s);if(void 0!==i&&!0===s.reflect){const o=(void 0!==s.converter?.toAttribute?s.converter:v).toAttribute(e,s.type);this._$Em=t,null==o?this.removeAttribute(i):this.setAttribute(i,o),this._$Em=null}}_$AK(t,e){const s=this.constructor,i=s._$Eh.get(t);if(void 0!==i&&this._$Em!==i){const t=s.getPropertyOptions(i),o="function"==typeof t.converter?{fromAttribute:t.converter}:void 0!==t.converter?.fromAttribute?t.converter:v;this._$Em=i;const r=o.fromAttribute(e,t.type);this[i]=r??this._$Ej?.get(i)??r,this._$Em=null}}requestUpdate(t,e,s,i=!1,o){if(void 0!==t){const r=this.constructor;if(!1===i&&(o=this[t]),s??=r.getPropertyOptions(t),!((s.hasChanged??b)(o,e)||s.useDefault&&s.reflect&&o===this._$Ej?.get(t)&&!this.hasAttribute(r._$Eu(t,s))))return;this.C(t,e,s)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:i,wrapped:o},r){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,r??e??this[t]),!0!==o||void 0!==r)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),!0===i&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}const t=this.scheduleUpdate();return null!=t&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(const[t,e]of this._$Ep)this[t]=e;this._$Ep=void 0}const t=this.constructor.elementProperties;if(t.size>0)for(const[e,s]of t){const{wrapped:t}=s,i=this[e];!0!==t||this._$AL.has(e)||void 0===i||this.C(e,void 0,s,i)}}let t=!1;const e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(e){throw t=!1,this._$EM(),e}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(t){}firstUpdated(t){}};w.elementStyles=[],w.shadowRootOptions={mode:"open"},w[f("elementProperties")]=new Map,w[f("finalized")]=new Map,y?.({ReactiveElement:w}),(g.reactiveElementVersions??=[]).push("2.1.2");const x=globalThis,A=t=>t,S=x.trustedTypes,C=S?S.createPolicy("lit-html",{createHTML:t=>t}):void 0,k="$lit$",E=`lit$${Math.random().toFixed(9).slice(2)}$`,T="?"+E,P=`<${T}>`,M=document,R=()=>M.createComment(""),L=t=>null===t||"object"!=typeof t&&"function"!=typeof t,O=Array.isArray,U="[ \t\n\f\r]",j=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,D=/-->/g,I=/>/g,N=RegExp(`>|${U}(?:([^\\s"'>=/]+)(${U}*=${U}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),H=/'/g,q=/"/g,z=/^(?:script|style|textarea|title)$/i,W=(t=>(e,...s)=>({_$litType$:t,strings:e,values:s}))(1),B=Symbol.for("lit-noChange"),V=Symbol.for("lit-nothing"),F=new WeakMap,G=M.createTreeWalker(M,129);function J(t,e){if(!O(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==C?C.createHTML(e):e}const K=(t,e)=>{const s=t.length-1,i=[];let o,r=2===e?"<svg>":3===e?"<math>":"",n=j;for(let e=0;e<s;e++){const s=t[e];let a,l,c=-1,d=0;for(;d<s.length&&(n.lastIndex=d,l=n.exec(s),null!==l);)d=n.lastIndex,n===j?"!--"===l[1]?n=D:void 0!==l[1]?n=I:void 0!==l[2]?(z.test(l[2])&&(o=RegExp("</"+l[2],"g")),n=N):void 0!==l[3]&&(n=N):n===N?">"===l[0]?(n=o??j,c=-1):void 0===l[1]?c=-2:(c=n.lastIndex-l[2].length,a=l[1],n=void 0===l[3]?N:'"'===l[3]?q:H):n===q||n===H?n=N:n===D||n===I?n=j:(n=N,o=void 0);const h=n===N&&t[e+1].startsWith("/>")?" ":"";r+=n===j?s+P:c>=0?(i.push(a),s.slice(0,c)+k+s.slice(c)+E+h):s+E+(-2===c?e:h)}return[J(t,r+(t[s]||"<?>")+(2===e?"</svg>":3===e?"</math>":"")),i]};class Q{constructor({strings:t,_$litType$:e},s){let i;this.parts=[];let o=0,r=0;const n=t.length-1,a=this.parts,[l,c]=K(t,e);if(this.el=Q.createElement(l,s),G.currentNode=this.el.content,2===e||3===e){const t=this.el.content.firstChild;t.replaceWith(...t.childNodes)}for(;null!==(i=G.nextNode())&&a.length<n;){if(1===i.nodeType){if(i.hasAttributes())for(const t of i.getAttributeNames())if(t.endsWith(k)){const e=c[r++],s=i.getAttribute(t).split(E),n=/([.?@])?(.*)/.exec(e);a.push({type:1,index:o,name:n[2],strings:s,ctor:"."===n[1]?et:"?"===n[1]?st:"@"===n[1]?it:tt}),i.removeAttribute(t)}else t.startsWith(E)&&(a.push({type:6,index:o}),i.removeAttribute(t));if(z.test(i.tagName)){const t=i.textContent.split(E),e=t.length-1;if(e>0){i.textContent=S?S.emptyScript:"";for(let s=0;s<e;s++)i.append(t[s],R()),G.nextNode(),a.push({type:2,index:++o});i.append(t[e],R())}}}else if(8===i.nodeType)if(i.data===T)a.push({type:2,index:o});else{let t=-1;for(;-1!==(t=i.data.indexOf(E,t+1));)a.push({type:7,index:o}),t+=E.length-1}o++}}static createElement(t,e){const s=M.createElement("template");return s.innerHTML=t,s}}function Z(t,e,s=t,i){if(e===B)return e;let o=void 0!==i?s._$Co?.[i]:s._$Cl;const r=L(e)?void 0:e._$litDirective$;return o?.constructor!==r&&(o?._$AO?.(!1),void 0===r?o=void 0:(o=new r(t),o._$AT(t,s,i)),void 0!==i?(s._$Co??=[])[i]=o:s._$Cl=o),void 0!==o&&(e=Z(t,o._$AS(t,e.values),o,i)),e}class Y{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){const{el:{content:e},parts:s}=this._$AD,i=(t?.creationScope??M).importNode(e,!0);G.currentNode=i;let o=G.nextNode(),r=0,n=0,a=s[0];for(;void 0!==a;){if(r===a.index){let e;2===a.type?e=new X(o,o.nextSibling,this,t):1===a.type?e=new a.ctor(o,a.name,a.strings,this,t):6===a.type&&(e=new ot(o,this,t)),this._$AV.push(e),a=s[++n]}r!==a?.index&&(o=G.nextNode(),r++)}return G.currentNode=M,i}p(t){let e=0;for(const s of this._$AV)void 0!==s&&(void 0!==s.strings?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}}class X{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,i){this.type=2,this._$AH=V,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=i,this._$Cv=i?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode;const e=this._$AM;return void 0!==e&&11===t?.nodeType&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=Z(this,t,e),L(t)?t===V||null==t||""===t?(this._$AH!==V&&this._$AR(),this._$AH=V):t!==this._$AH&&t!==B&&this._(t):void 0!==t._$litType$?this.$(t):void 0!==t.nodeType?this.T(t):(t=>O(t)||"function"==typeof t?.[Symbol.iterator])(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==V&&L(this._$AH)?this._$AA.nextSibling.data=t:this.T(M.createTextNode(t)),this._$AH=t}$(t){const{values:e,_$litType$:s}=t,i="number"==typeof s?this._$AC(t):(void 0===s.el&&(s.el=Q.createElement(J(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===i)this._$AH.p(e);else{const t=new Y(i,this),s=t.u(this.options);t.p(e),this.T(s),this._$AH=t}}_$AC(t){let e=F.get(t.strings);return void 0===e&&F.set(t.strings,e=new Q(t)),e}k(t){O(this._$AH)||(this._$AH=[],this._$AR());const e=this._$AH;let s,i=0;for(const o of t)i===e.length?e.push(s=new X(this.O(R()),this.O(R()),this,this.options)):s=e[i],s._$AI(o),i++;i<e.length&&(this._$AR(s&&s._$AB.nextSibling,i),e.length=i)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){const e=A(t).nextSibling;A(t).remove(),t=e}}setConnected(t){void 0===this._$AM&&(this._$Cv=t,this._$AP?.(t))}}class tt{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,i,o){this.type=1,this._$AH=V,this._$AN=void 0,this.element=t,this.name=e,this._$AM=i,this.options=o,s.length>2||""!==s[0]||""!==s[1]?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=V}_$AI(t,e=this,s,i){const o=this.strings;let r=!1;if(void 0===o)t=Z(this,t,e,0),r=!L(t)||t!==this._$AH&&t!==B,r&&(this._$AH=t);else{const i=t;let n,a;for(t=o[0],n=0;n<o.length-1;n++)a=Z(this,i[s+n],e,n),a===B&&(a=this._$AH[n]),r||=!L(a)||a!==this._$AH[n],a===V?t=V:t!==V&&(t+=(a??"")+o[n+1]),this._$AH[n]=a}r&&!i&&this.j(t)}j(t){t===V?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}}class et extends tt{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===V?void 0:t}}class st extends tt{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==V)}}class it extends tt{constructor(t,e,s,i,o){super(t,e,s,i,o),this.type=5}_$AI(t,e=this){if((t=Z(this,t,e,0)??V)===B)return;const s=this._$AH,i=t===V&&s!==V||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,o=t!==V&&(s===V||i);i&&this.element.removeEventListener(this.name,this,s),o&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){"function"==typeof this._$AH?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}}class ot{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){Z(this,t)}}const rt=x.litHtmlPolyfillSupport;rt?.(Q,X),(x.litHtmlVersions??=[]).push("3.3.3");const nt=globalThis;class at extends w{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){const t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){const e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=((t,e,s)=>{const i=s?.renderBefore??e;let o=i._$litPart$;if(void 0===o){const t=s?.renderBefore??null;i._$litPart$=o=new X(e.insertBefore(R(),t),t,void 0,s??{})}return o._$AI(t),o})(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return B}}at._$litElement$=!0,at.finalized=!0,nt.litElementHydrateSupport?.({LitElement:at});const lt=nt.litElementPolyfillSupport;lt?.({LitElement:at}),(nt.litElementVersions??=[]).push("4.2.2");const ct={attribute:!0,type:String,converter:v,reflect:!1,hasChanged:b},dt=(t=ct,e,s)=>{const{kind:i,metadata:o}=s;let r=globalThis.litPropertyMetadata.get(o);if(void 0===r&&globalThis.litPropertyMetadata.set(o,r=new Map),"setter"===i&&((t=Object.create(t)).wrapped=!0),r.set(s.name,t),"accessor"===i){const{name:i}=s;return{set(s){const o=e.get.call(this);e.set.call(this,s),this.requestUpdate(i,o,t,!0,s)},init(e){return void 0!==e&&this.C(i,void 0,t,e),e}}}if("setter"===i){const{name:i}=s;return function(s){const o=this[i];e.call(this,s),this.requestUpdate(i,o,t,!0,s)}}throw Error("Unsupported decorator location: "+i)};function ht(t){return(e,s)=>"object"==typeof s?dt(t,e,s):((t,e,s)=>{const i=e.hasOwnProperty(s);return e.constructor.createProperty(s,t),i?Object.getOwnPropertyDescriptor(e,s):void 0})(t,e,s)}function pt(t){return ht({...t,state:!0,attribute:!1})}const ut={title:"Title",view:"Show",entry_id:"Account",label:"Start with label",list:"Shopping list",show_checked:"Show checked items",plan:"Meal plan",days:"Days to show",start:"Start on"},gt="|";class mt extends at{constructor(){super(...arguments),this.lists=[],this.plans=[],this.loadedLists=!1}setConfig(t){this.config=t}updated(){this.hass&&!this.loadedLists&&(this.loadedLists=!0,this.hass.callWS({type:"recipesage/shopping/lists"}).then(t=>this.lists=t).catch(()=>this.lists=[]),this.hass.callWS({type:"recipesage/meal_plan/plans"}).then(t=>this.plans=t).catch(()=>this.plans=[]))}render(){if(!this.config)return W``;const t={view:"overview",show_checked:!0,days:7,start:"week",...this.config};return this.config.entry_id&&this.config.list_id&&(t.list=`${this.config.entry_id}${gt}${this.config.list_id}`),this.config.entry_id&&this.config.plan_id&&(t.plan=`${this.config.entry_id}${gt}${this.config.plan_id}`),W`
      <ha-form
        .hass=${this.hass}
        .data=${t}
        .schema=${function(t,e=[],s=[]){const i=[{name:"title",selector:{text:{}}},{name:"view",selector:{select:{mode:"dropdown",options:[{value:"overview",label:"Connected accounts"},{value:"recipes",label:"Recipes"},{value:"shopping_list",label:"Shopping list"},{value:"meal_plan",label:"Meal plan"}]}}}],o=t.view??"overview";return"recipes"===o&&i.push({name:"entry_id",selector:{config_entry:{integration:"recipesage"}}},{name:"label",selector:{text:{}}}),"shopping_list"===o&&i.push({name:"list",selector:{select:{mode:"dropdown",options:e.map(t=>({value:`${t.entry_id}${gt}${t.list_id}`,label:`${t.title} (${t.account})`}))}}},{name:"show_checked",selector:{boolean:{}}}),"meal_plan"===o&&i.push({name:"plan",selector:{select:{mode:"dropdown",options:s.map(t=>({value:`${t.entry_id}${gt}${t.plan_id}`,label:`${t.title} (${t.account})`}))}}},{name:"days",selector:{number:{min:1,max:31,mode:"box"}}},{name:"start",selector:{select:{mode:"dropdown",options:[{value:"week",label:"The start of the week"},{value:"today",label:"Today"}]}}}),i}(this.config,this.lists,this.plans)}
        .computeLabel=${t=>ut[t.name]??t.name}
        @value-changed=${this.valueChanged}
      ></ha-form>
    `}valueChanged(t){const e=function(t){const{list:e,plan:s,...i}=t,o={...i};if("shopping_list"===o.view&&"string"==typeof e&&e.includes(gt)){const[t,s]=e.split(gt);o.entry_id=t,o.list_id=s}if("meal_plan"===o.view&&"string"==typeof s&&s.includes(gt)){const[t,e]=s.split(gt);o.entry_id=t,o.plan_id=e}for(const t of Object.keys(o))""!==o[t]&&void 0!==o[t]||delete o[t];return"overview"===o.view&&delete o.view,"shopping_list"!==o.view&&(delete o.list_id,delete o.show_checked),"meal_plan"!==o.view&&(delete o.plan_id,delete o.days,delete o.start),"recipes"!==o.view&&delete o.label,o.view||delete o.entry_id,o}(t.detail.value);this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:e},bubbles:!0,composed:!0}))}}t([ht({attribute:!1})],mt.prototype,"hass",void 0),t([pt()],mt.prototype,"config",void 0),t([pt()],mt.prototype,"lists",void 0),t([pt()],mt.prototype,"plans",void 0);function $t(t,e){window.customElements.get(t)||window.customElements.define(t,e)}const yt=["sunday","monday","tuesday","wednesday","thursday","friday","saturday"];function ft(t){const e=t=>String(t).padStart(2,"0");return`${t.getFullYear()}-${e(t.getMonth()+1)}-${e(t.getDate())}`}function vt(t){const[e,s,i]=t.split("-").map(Number);return new Date(e,s-1,i)}function bt(t,e){const s=vt(t);return s.setDate(s.getDate()+e),ft(s)}class _t extends at{constructor(){super(...arguments),this.accounts=[],this.suggestions=[],this.started=!1}disconnectedCallback(){super.disconnectedCallback(),this.unsubscribe?.(),this.unsubscribe=void 0,this.started=!1,clearTimeout(this.toastTimer),clearTimeout(this.searchTimer)}updated(t){if(t.has("adding")&&this.adding){const t=this.shadowRoot?.querySelector("form.add input");t?.focus(),t?.scrollIntoView?.({block:"nearest"})}(t.has("hass")||t.has("config"))&&this.hass&&this.config&&!this.started&&(this.started=!0,this.start())}get plan(){return this.accounts.find(t=>t.entry_id===this.actingAs)??this.accounts[0]}get dayCount(){return Math.min(31,Math.max(1,Math.round(this.config?.days??7)))}get days(){return this.from?Array.from({length:this.dayCount},(t,e)=>bt(this.from,e)):[]}home(){const t=ft(new Date);return"today"===this.config?.start?t:function(t,e){return bt(t,-(vt(t).getDay()-e+7)%7)}(t,function(t){const e=yt.indexOf(t?.locale?.first_weekday??"");return-1===e?1:e}(this.hass))}async start(){const t=this.config;try{const e=await this.hass.callWS({type:"recipesage/meal_plan/plans"}),s=t.plan_id??e[0]?.plan_id;this.accounts=e.filter(t=>t.plan_id===s);const i=this.accounts.find(e=>e.entry_id===t.entry_id)??this.accounts[0];if(!i)return void(this.error="That meal plan isn't available. Check the card's settings.");this.actingAs=i.entry_id,await this.show(this.home())}catch(t){this.error=xt(t,"Could not load the meal plan.")}}async show(t){const e=this.plan;if(this.hass?.connection&&e){this.unsubscribe?.(),this.unsubscribe=void 0,this.from=t,this.items=void 0;try{this.unsubscribe=await this.hass.connection.subscribeMessage(t=>{this.items=t.items,this.window=t.window},{type:"recipesage/meal_plan/subscribe",entry_id:e.entry_id,plan_id:e.plan_id,start:t,end:bt(t,this.dayCount-1)})}catch(t){this.error=xt(t,"Could not load the meal plan.")}}}canGo(t){if(!this.from||!this.window)return!0;const e=bt(this.from,t);return e<=this.window.end&&bt(e,this.dayCount-1)>=this.window.start}go(t){this.from&&this.canGo(t)&&this.show(bt(this.from,t))}async write(t,e,s){const i=this.plan;if(!this.hass||!i)return!1;try{const o=await this.hass.callWS({type:`recipesage/meal_plan/${t}`,entry_id:i.entry_id,plan_id:i.plan_id,...e});return this.error=void 0,s&&this.showToast(s,o.journal_id,i.entry_id),!0}catch(t){return this.error=xt(t,"That change wasn't made."),!1}}showToast(t,e,s){clearTimeout(this.toastTimer),this.toast={text:t,journalId:e,entryId:s},this.toastTimer=setTimeout(()=>this.toast=void 0,8e3)}async undo(){const t=this.toast;if(this.hass&&t?.journalId){this.toast=void 0;try{await this.hass.callWS({type:"recipesage/undo",entry_id:t.entryId,journal_id:t.journalId}),this.error=void 0}catch(t){this.error=xt(t,"Couldn't undo that.")}}}add(t,e,s,i=""){if(!(s=s.trim()))return Promise.resolve(!1);const o=this.suggestions.find(t=>t.title.toLowerCase()===s.toLowerCase());return this.write("add",{date:t,meal:e,title:s,recipe_id:o?.id??null,...i.trim()?{notes:i.trim()}:{}},`Added ${s}`)}updateItem(t,e){const s=Object.fromEntries(Object.entries(e).filter(([e,s])=>void 0!==s&&!((e,s)=>"meal"===e?s.toLowerCase()===t.meal.toLowerCase():s===t[e])(e,s)));if(0===Object.keys(s).length)return Promise.resolve(!0);const i="date"in s||"meal"in s;return this.write("update",{item_id:t.id,updated_at:t.updated_at,...s},i?`Moved ${t.title}`:`Changed ${t.title}`)}removeItem(t){return this.write("delete",{items:{[t.id]:t.updated_at}},`Removed ${t.title}`)}reorder(t,e){const s=(this.items??[]).filter(e=>e.date===t.date&&e.meal.toLowerCase()===t.meal.toLowerCase()&&e.id!==t.id);return s.splice(Math.max(0,Math.min(e,s.length)),0,t),this.write("reorder",{date:t.date,meal:t.meal,item_ids:s.map(t=>t.id)},"")}drop(t,e,s,i){if(t.date===e&&t.meal.toLowerCase()===s.toLowerCase()){if(!i||i.id===t.id)return Promise.resolve(!0);const o=(this.items??[]).filter(t=>t.date===e&&t.meal.toLowerCase()===s.toLowerCase()),r=o.filter(e=>e.id!==t.id);return this.reorder(t,r.findIndex(t=>t.id===i.id))}return this.updateItem(t,{date:e,meal:s})}searchRecipes(t){clearTimeout(this.searchTimer);const e=this.plan;!this.hass||!e||t.trim().length<2||(this.searchTimer=setTimeout(async()=>{try{const s=await this.hass.callWS({type:"recipesage/recipes/list",entry_id:e.entry_id,query:t.trim()});this.suggestions=s.recipes.slice(0,20)}catch{this.suggestions=[]}},250))}defaultMeal(){const t=this.plan?.meals??[];return(t.find(t=>"dinner"===t.value.toLowerCase())??t[0])?.value??"dinner"}render(){const t=this.plan,e=this.days,s=ft(new Date);return W`
      <div class="nav">
        <button class="icon" aria-label="Earlier" ?disabled=${!this.canGo(-this.dayCount)} @click=${()=>this.go(-this.dayCount)}>
          ‹
        </button>
        <button class="link" @click=${()=>{this.show(this.home())}}>Today</button>
        <button class="icon" aria-label="Later" ?disabled=${!this.canGo(this.dayCount)} @click=${()=>this.go(this.dayCount)}>
          ›
        </button>
        <span class="range">${e.length?`${wt(e[0],!1)} – ${wt(e[e.length-1],!1)}`:""}</span>
        ${this.accounts.length>1?W`<label class="acting"
              >Acting as
              <select @change=${t=>this.actingAs=t.target.value}>
                ${this.accounts.map(t=>W`<option value=${t.entry_id} ?selected=${t.entry_id===this.actingAs}>${t.account}</option>`)}
              </select></label
            >`:V}
      </div>
      ${this.error?W`<p class="error">${this.error}</p>`:V}
      ${void 0!==this.items&&t?W`<div class="days">
            ${function(t,e,s){const i=s.map(t=>t.value.toLowerCase());return e.map(e=>{const o=new Map;for(const s of t.filter(t=>t.date===e)){const t=s.meal.toLowerCase();o.set(t,[...o.get(t)??[],s])}const r=t=>i.includes(t)?i.indexOf(t):i.length;return{date:e,meals:[...o.entries()].sort(([t],[e])=>r(t)-r(e)||t.localeCompare(e)).map(([,t])=>{return{meal:t[0].meal,label:(e=t[0].meal,s.find(t=>t.value.toLowerCase()===e.toLowerCase())?.label??e),items:t};var e})}})}(this.items,e,t.meals).map(t=>this.renderDay(t,t.date===s))}
          </div>`:this.error?V:W`<p class="muted">Loading…</p>`}
      ${this.toast?W`<div class="toast" role="status">
            <span>${this.toast.text}</span>
            ${this.toast.journalId?W`<button class="link" @click=${()=>{this.undo()}}>Undo</button>`:V}
          </div>`:V}
    `}renderDay(t,e){return W`
      <section
        class="day ${e?"today":""}"
        data-date=${t.date}
        @dragover=${t=>this.dragged&&t.preventDefault()}
        @drop=${e=>this.onDrop(e,t.date)}
      >
        <header>
          <h4>${wt(t.date,!0)}</h4>
          <button class="icon" aria-label="Add to ${wt(t.date,!0)}" @click=${()=>this.adding=t.date}>
            +
          </button>
        </header>
        ${this.adding===t.date?this.renderAdd(t.date):V}
        ${t.meals.map(e=>W`
            <div
              class="meal"
              data-meal=${e.meal}
              @dragover=${t=>this.dragged&&t.preventDefault()}
              @drop=${s=>this.onDrop(s,t.date,e.meal)}
            >
              <h5>${e.label}</h5>
              <ul>
                ${e.items.map((t,s)=>this.renderItem(t,s,e.items.length))}
              </ul>
            </div>
          `)}
      </section>
    `}renderItem(t,e,s){if(this.editing===t.id)return this.renderEdit(t);const i=[t.recipe_title&&t.recipe_title!==t.title?t.recipe_title:"",t.notes,t.created_by&&`added by ${t.created_by}`,t.last_edited_by&&`changed by ${t.last_edited_by}`].filter(Boolean).join(" · ");return W`
      <li
        data-id=${t.id}
        draggable="true"
        @dragstart=${e=>{this.dragged=t,e.dataTransfer?.setData("text/plain",t.title)}}
        @dragend=${()=>this.dragged=void 0}
        @drop=${e=>this.onDrop(e,t.date,t.meal,t)}
      >
        <span class="title" @dblclick=${()=>this.editing=t.id}>
          ${t.title}${i?W`<small>${i}</small>`:V}
        </span>
        ${s>1?W`<button class="icon" aria-label="Move ${t.title} up" ?disabled=${0===e}
                @click=${()=>{this.reorder(t,e-1)}}>↑</button>
              <button class="icon" aria-label="Move ${t.title} down" ?disabled=${e===s-1}
                @click=${()=>{this.reorder(t,e+1)}}>↓</button>`:V}
        <button class="icon" aria-label="Edit ${t.title}" @click=${()=>this.editing=t.id}>✎</button>
        <button class="icon" aria-label="Remove ${t.title}" @click=${()=>{this.removeItem(t)}}>×</button>
      </li>
    `}renderMealSelect(t){const e=this.plan?.meals??[],s=e.some(e=>e.value.toLowerCase()===t.toLowerCase());return W`<select name="meal" aria-label="Meal">
      ${e.map(e=>W`<option value=${e.value} ?selected=${e.value.toLowerCase()===t.toLowerCase()}>${e.label}</option>`)}
      ${s?V:W`<option value=${t} selected>${t}</option>`}
    </select>`}renderEdit(t){return W`
      <li class="edit">
        <form @submit=${async e=>{e.preventDefault();const s=new FormData(e.target);await this.updateItem(t,{title:String(s.get("title")??"").trim()||t.title,date:String(s.get("date")??"")||t.date,meal:String(s.get("meal")??"")||t.meal,notes:String(s.get("notes")??"")})&&(this.editing=void 0)}} @keydown=${t=>"Escape"===t.key&&(this.editing=void 0)}>
          <input name="title" .value=${t.title} aria-label="Title" maxlength="254" required />
          <div class="row">
            <input name="date" type="date" .value=${t.date} aria-label="Date" required />
            ${this.renderMealSelect(t.meal)}
          </div>
          <textarea name="notes" .value=${t.notes} aria-label="Notes" placeholder="Notes" rows="2"></textarea>
          <div class="row">
            <button type="submit">Save</button>
            <button type="button" class="link" @click=${()=>this.editing=void 0}>Cancel</button>
          </div>
        </form>
      </li>
    `}renderAdd(t){const e=`recipes-${t}`;return W`
      <form class="add" @submit=${async e=>{e.preventDefault();const s=new FormData(e.target);await this.add(t,String(s.get("meal")),String(s.get("title")??""))&&(this.adding=void 0,this.suggestions=[])}} @keydown=${t=>"Escape"===t.key&&(this.adding=void 0)}>
        <input
          name="title"
          list=${e}
          placeholder="Recipe or dish"
          aria-label="Recipe or dish"
          maxlength="254"
          autocomplete="off"
          required
          @input=${t=>this.searchRecipes(t.target.value)}
        />
        <datalist id=${e}>${this.suggestions.map(t=>W`<option value=${t.title}></option>`)}</datalist>
        <div class="row">
          ${this.renderMealSelect(this.defaultMeal())}
          <button type="submit">Add</button>
          <button type="button" class="link" @click=${()=>this.adding=void 0}>Cancel</button>
        </div>
      </form>
    `}onDrop(t,e,s,i){const o=this.dragged;o&&(t.preventDefault(),t.stopPropagation(),this.dragged=void 0,this.drop(o,e,s??o.meal,i))}}function wt(t,e){return vt(t).toLocaleDateString(void 0,{...e?{weekday:"short"}:{},day:"numeric",month:"short"})}function xt(t,e){const s=t?.message;return s?`${e} ${s}`:e}_t.styles=n`
    :host {
      display: block;
    }
    .nav {
      display: flex;
      align-items: center;
      gap: 4px;
      flex-wrap: wrap;
      margin-bottom: 8px;
    }
    .range {
      color: var(--secondary-text-color);
      margin-left: 4px;
    }
    .acting {
      margin-left: auto;
      color: var(--secondary-text-color);
    }
    .days {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
      gap: 8px;
    }
    .day {
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      padding: 6px 8px;
      min-height: 60px;
    }
    .day.today {
      border-color: var(--primary-color);
    }
    .day header {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    h4 {
      margin: 0;
      font-weight: 500;
    }
    .today h4 {
      color: var(--primary-color);
    }
    h5 {
      margin: 6px 0 2px;
      font-weight: 500;
      font-size: 0.85em;
      color: var(--secondary-text-color);
    }
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    li {
      display: flex;
      align-items: center;
      gap: 2px;
      padding: 2px 0;
      cursor: grab;
    }
    li.edit {
      cursor: default;
    }
    li .title {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    small {
      color: var(--secondary-text-color);
      font-size: 0.8em;
      /* Long notes would stretch the day; the editor shows them in full. */
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 3;
      line-clamp: 3;
      overflow: hidden;
    }
    form {
      display: flex;
      flex-direction: column;
      gap: 4px;
      width: 100%;
      margin-top: 4px;
    }
    .row {
      display: flex;
      gap: 4px;
      flex-wrap: wrap;
    }
    input,
    select,
    textarea {
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, var(--ha-card-background));
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 4px 6px;
      min-width: 0;
    }
    button {
      font: inherit;
      cursor: pointer;
      color: var(--primary-color);
      background: none;
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 2px 8px;
    }
    button.icon,
    button.link {
      border: none;
      padding: 2px 4px;
    }
    button.icon {
      color: var(--secondary-text-color);
    }
    button:disabled {
      opacity: 0.4;
      cursor: default;
    }
    .toast {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-top: 8px;
      padding: 6px 10px;
      border-radius: 6px;
      background: var(--secondary-background-color);
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color);
    }
  `,t([ht({attribute:!1})],_t.prototype,"hass",void 0),t([ht({attribute:!1})],_t.prototype,"config",void 0),t([pt()],_t.prototype,"items",void 0),t([pt()],_t.prototype,"window",void 0),t([pt()],_t.prototype,"accounts",void 0),t([pt()],_t.prototype,"actingAs",void 0),t([pt()],_t.prototype,"from",void 0),t([pt()],_t.prototype,"error",void 0),t([pt()],_t.prototype,"editing",void 0),t([pt()],_t.prototype,"adding",void 0),t([pt()],_t.prototype,"suggestions",void 0),t([pt()],_t.prototype,"toast",void 0);const At="mine";function St(t){const e=/^\[(.+)\]$/.exec(t.trim());return e?e[1]:void 0}class Ct extends at{constructor(){super(...arguments),this.source=At,this.label="",this.query="",this.busy=!1,this.started=!1,this.request=0}updated(t){(t.has("hass")||t.has("config"))&&this.hass&&this.config&&!this.started&&(this.started=!0,this.source=this.config.source??At,this.label=this.config.label??"",this.load())}get entryId(){return this.config?.entry_id||this.sources?.entry_id}async load(){if(this.hass)try{this.sources=await this.hass.callWS({type:"recipesage/recipes/sources",...this.config?.entry_id?{entry_id:this.config.entry_id}:{}}),await this.loadList()}catch(t){this.error=kt(t,"Could not load recipes.")}}async loadList(){if(!this.hass)return;const t=++this.request;this.busy=!0;try{const e=await this.hass.callWS({type:"recipesage/recipes/list",entry_id:this.entryId,source:this.source,...this.label?{label:this.label}:{},...this.query?{query:this.query}:{}});t===this.request&&(this.list=e,this.error=void 0)}catch(e){t===this.request&&(this.error=kt(e,"Could not load recipes."))}finally{t===this.request&&(this.busy=!1)}}async open(t){if(this.hass){this.busy=!0;try{this.recipe=await this.hass.callWS({type:"recipesage/recipes/get",entry_id:this.entryId,recipe_id:t}),this.error=void 0}catch(t){this.error=kt(t,"Could not open that recipe.")}finally{this.busy=!1}}}onSource(t){this.source=t.target.value,this.label="",this.loadList()}onLabel(t){this.label=t.target.value,this.loadList()}onQuery(t){this.query=t.target.value,clearTimeout(this.searchTimer),this.searchTimer=setTimeout(()=>{this.loadList()},250)}get labelOptions(){if(this.source===At)return this.sources?.labels??[];const t=new Set;for(const e of this.list?.recipes??[])e.labels.forEach(e=>t.add(e));return this.label&&t.add(this.label),[...t].sort((t,e)=>t.localeCompare(e))}render(){return this.recipe?this.renderRecipe(this.recipe):W`
      <div class="filters">
        ${this.sources&&this.sources.friends.length?W`<select aria-label="Whose recipes" @change=${this.onSource}>
              <option value=${At} ?selected=${this.source===At}>My recipes</option>
              ${this.sources.friends.map(t=>W`<option value=${t.id} ?selected=${this.source===t.id}>${t.name}</option>`)}
            </select>`:V}
        <select aria-label="Label" @change=${this.onLabel}>
          <option value="" ?selected=${!this.label}>All labels</option>
          ${this.labelOptions.map(t=>W`<option value=${t} ?selected=${this.label===t}>${t}</option>`)}
        </select>
        <input type="search" placeholder="Search titles" aria-label="Search titles" .value=${this.query} @input=${this.onQuery} />
      </div>
      ${this.error?W`<p class="error">${this.error}</p>`:V}
      ${this.renderList()}
    `}renderList(){if(!this.list)return W`<p class="muted">Loading…</p>`;if(0===this.list.recipes.length)return W`<p class="muted">No recipes match.</p>`;const t=this.list.total-this.list.recipes.length;return W`
      <ul class="recipes">
        ${this.list.recipes.map(t=>W`
            <li>
              <button @click=${()=>{this.open(t.id)}}>
                <span class="title">${t.title}</span>
                ${t.labels.length?W`<span class="labels">${t.labels.join(" · ")}</span>`:V}
              </button>
            </li>
          `)}
      </ul>
      ${t>0?W`<p class="muted">${t} more. Search or pick a label to narrow the list.</p>`:V}
    `}renderRecipe(t){const e=[t.servings&&`Serves: ${t.servings}`,t.active_time&&`Active: ${t.active_time}`,t.total_time&&`Total: ${t.total_time}`].filter(Boolean);return W`
      <button class="back" @click=${()=>this.recipe=void 0}>← All recipes</button>
      <h2>${t.title}</h2>
      ${t.owner_name&&this.source!==At?W`<p class="muted">From ${t.owner_name}</p>`:V}
      ${t.description?W`<p>${t.description}</p>`:V}
      ${e.length?W`<p class="facts">${e.join(" · ")}</p>`:V}
      ${t.labels.length?W`<p class="labels">${t.labels.join(" · ")}</p>`:V}
      ${t.ingredients.length?W`<h3>Ingredients</h3>
            <ul class="ingredients">
              ${t.ingredients.map(t=>{const e=St(t);return e?W`<li class="section">${e}</li>`:W`<li>${t}</li>`})}
            </ul>`:V}
      ${t.instructions.length?W`<h3>Directions</h3>${this.renderSteps(t.instructions)}`:V}
      ${t.notes?W`<h3>Notes</h3><p class="notes">${t.notes}</p>`:V}
      ${t.source||t.source_url?W`<p class="muted">Source: ${t.source||t.source_url}</p>`:V}
    `}renderSteps(t){const e=[{steps:[]}];for(const s of t){const t=St(s);t?e.push({header:t,steps:[]}):e[e.length-1].steps.push(s)}return e.filter(t=>t.header||t.steps.length).map(t=>W`
          ${t.header?W`<h4>${t.header}</h4>`:V}
          <ol class="steps">
            ${t.steps.map(t=>W`<li>${t}</li>`)}
          </ol>
        `)}}function kt(t,e){const s=t?.message;return s?`${e} (${s})`:e}Ct.styles=n`
    :host {
      display: block;
    }
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 8px;
    }
    select,
    input {
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, var(--ha-card-background));
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 6px 8px;
      min-width: 0;
    }
    input {
      flex: 1 1 140px;
    }
    ul.recipes {
      list-style: none;
      margin: 0;
      padding: 0;
      max-height: 420px;
      overflow-y: auto;
    }
    ul.recipes button {
      all: unset;
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
      width: 100%;
      padding: 8px 4px;
      cursor: pointer;
      border-bottom: 1px solid var(--divider-color);
    }
    ul.recipes button:hover,
    ul.recipes button:focus-visible {
      background: var(--secondary-background-color);
    }
    .labels,
    .muted,
    .facts {
      color: var(--secondary-text-color);
      font-size: 0.9em;
    }
    .back {
      all: unset;
      cursor: pointer;
      color: var(--primary-color);
    }
    h2 {
      margin: 8px 0 4px;
      font-size: 1.3em;
    }
    h3 {
      margin: 16px 0 4px;
      font-size: 1.05em;
    }
    h4 {
      margin: 8px 0 2px;
    }
    li.section {
      list-style: none;
      font-weight: 500;
      margin: 8px 0 2px -1em;
    }
    .steps li {
      margin-bottom: 6px;
    }
    .notes {
      white-space: pre-line;
    }
    .error {
      color: var(--error-color);
    }
  `,t([ht({attribute:!1})],Ct.prototype,"hass",void 0),t([ht({attribute:!1})],Ct.prototype,"config",void 0),t([pt()],Ct.prototype,"sources",void 0),t([pt()],Ct.prototype,"list",void 0),t([pt()],Ct.prototype,"recipe",void 0),t([pt()],Ct.prototype,"source",void 0),t([pt()],Ct.prototype,"label",void 0),t([pt()],Ct.prototype,"query",void 0),t([pt()],Ct.prototype,"error",void 0),t([pt()],Ct.prototype,"busy",void 0);class Et extends at{constructor(){super(...arguments),this.accounts=[],this.started=!1}disconnectedCallback(){super.disconnectedCallback(),this.unsubscribe?.(),this.unsubscribe=void 0,this.started=!1,clearTimeout(this.toastTimer)}updated(t){(t.has("hass")||t.has("config"))&&this.hass&&this.config&&!this.started&&(this.started=!0,this.start())}get listRef(){return this.accounts.find(t=>t.entry_id===this.actingAs)??this.accounts[0]}async start(){const t=this.hass,e=this.config;try{const s=await t.callWS({type:"recipesage/shopping/lists"}),i=e.list_id??s[0]?.list_id;this.accounts=s.filter(t=>t.list_id===i);const o=this.accounts.find(t=>t.entry_id===e.entry_id)??this.accounts[0];if(!o)return void(this.error="That shopping list isn't available. Check the card's settings.");if(this.actingAs=o.entry_id,!t.connection)return;this.unsubscribe=await t.connection.subscribeMessage(t=>{this.items=t.items},{type:"recipesage/shopping/subscribe",entry_id:o.entry_id,list_id:o.list_id})}catch(t){this.error=Tt(t,"Could not load the shopping list.")}}async write(t,e,s){const i=this.listRef;if(this.hass&&i)try{const o=await this.hass.callWS({type:`recipesage/shopping/${t}`,entry_id:i.entry_id,list_id:i.list_id,...e});this.error=void 0,this.showToast(s,o.journal_id,i.entry_id)}catch(t){this.error=Tt(t,"That change wasn't made.")}}showToast(t,e,s){clearTimeout(this.toastTimer),this.toast={text:t,journalId:e,entryId:s},this.toastTimer=setTimeout(()=>this.toast=void 0,8e3)}async undo(){const t=this.toast;if(this.hass&&t?.journalId){this.toast=void 0;try{await this.hass.callWS({type:"recipesage/undo",entry_id:t.entryId,journal_id:t.journalId}),this.error=void 0}catch(t){this.error=Tt(t,"Couldn't undo that.")}}}toggle(t){return this.write("update",{item_id:t.id,updated_at:t.updated_at,completed:!t.completed},`${t.completed?"Unchecked":"Checked"} ${t.title}`)}rename(t,e){return this.editing!==t.id?Promise.resolve():(this.editing=void 0,(e=e.trim())&&e!==t.title?this.write("update",{item_id:t.id,updated_at:t.updated_at,title:e},`Renamed to ${e}`):Promise.resolve())}removeItems(t){const e=1===t.length?`Removed ${t[0].title}`:`Removed ${t.length} items`;return this.write("delete",{items:Object.fromEntries(t.map(t=>[t.id,t.updated_at]))},e)}add(t){return(t=t.trim())?this.write("add",{title:t},`Added ${t}`):Promise.resolve()}onAdd(t){t.preventDefault();const e=t.target.querySelector("input");this.add(e.value),e.value=""}render(){const t=this.items?.filter(t=>!t.completed)??[],e=this.items?.filter(t=>t.completed)??[],s=this.config?.show_checked??!0;return W`
      ${this.accounts.length>1?W`<label class="acting"
            >Acting as
            <select @change=${t=>this.actingAs=t.target.value}>
              ${this.accounts.map(t=>W`<option value=${t.entry_id} ?selected=${t.entry_id===this.actingAs}>${t.account}</option>`)}
            </select></label
          >`:V}
      <form class="add" @submit=${this.onAdd}>
        <input type="text" placeholder="Add an item" aria-label="Add an item" maxlength="254" />
        <button type="submit">Add</button>
      </form>
      ${this.error?W`<p class="error">${this.error}</p>`:V}
      ${void 0===this.items?this.error?V:W`<p class="muted">Loading…</p>`:W`
            ${0===t.length?W`<p class="muted">Nothing to buy.</p>`:V}
            ${function(t){const e=new Map;for(const s of t){const t=s.category??"";e.set(t,[...e.get(t)??[],s])}return[...e.entries()].sort(([t],[e])=>""===t?1:""===e?-1:t.localeCompare(e)).map(([t,e])=>[t||"Other",e])}(t).map(([t,e])=>W`<h4>${t}</h4>
                <ul>
                  ${e.map(t=>this.renderItem(t))}
                </ul>`)}
            ${s&&e.length?W`<div class="done-header">
                    <h4>Checked (${e.length})</h4>
                    <button class="link" @click=${()=>{this.removeItems(e)}}>Remove checked</button>
                  </div>
                  <ul class="done">
                    ${e.map(t=>this.renderItem(t))}
                  </ul>`:V}
          `}
      ${this.toast?W`<div class="toast" role="status">
            <span>${this.toast.text}</span>
            ${this.toast.journalId?W`<button class="link" @click=${()=>{this.undo()}}>Undo</button>`:V}
          </div>`:V}
    `}renderItem(t){const e=[t.created_by&&`added by ${t.created_by}`,t.last_edited_by&&`changed by ${t.last_edited_by}`].filter(Boolean).join(" · ");return W`
      <li data-id=${t.id}>
        <input
          type="checkbox"
          .checked=${t.completed}
          aria-label=${t.completed?`Uncheck ${t.title}`:`Check ${t.title}`}
          @change=${()=>{this.toggle(t)}}
        />
        ${this.editing===t.id?W`<input
              class="rename"
              .value=${t.title}
              aria-label="New name"
              @keydown=${e=>{"Enter"===e.key&&this.rename(t,e.target.value),"Escape"===e.key&&(this.editing=void 0)}}
              @blur=${e=>{this.rename(t,e.target.value)}}
            />`:W`<span class="title" @dblclick=${()=>this.editing=t.id}>
              ${t.title}${e?W`<small>${e}</small>`:V}
            </span>`}
        <button class="icon" aria-label="Rename ${t.title}" @click=${()=>this.editing=t.id}>✎</button>
        <button class="icon" aria-label="Remove ${t.title}" @click=${()=>{this.removeItems([t])}}>×</button>
      </li>
    `}}function Tt(t,e){const s=t?.message;return s?`${e} ${s}`:e}Et.styles=n`
    :host {
      display: block;
    }
    form.add {
      display: flex;
      gap: 8px;
      margin-bottom: 8px;
    }
    input[type="text"],
    input.rename,
    select {
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, var(--ha-card-background));
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 6px 8px;
      min-width: 0;
    }
    form.add input {
      flex: 1;
    }
    button {
      font: inherit;
      cursor: pointer;
      color: var(--primary-color);
      background: none;
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 4px 10px;
    }
    button.icon,
    button.link {
      border: none;
      padding: 2px 6px;
    }
    button.icon {
      color: var(--secondary-text-color);
    }
    .acting {
      display: block;
      margin-bottom: 8px;
      color: var(--secondary-text-color);
    }
    h4 {
      margin: 12px 0 4px;
      color: var(--secondary-text-color);
      font-weight: 500;
    }
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    li {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 4px 0;
      border-bottom: 1px solid var(--divider-color);
    }
    li .title {
      flex: 1;
      display: flex;
      flex-direction: column;
    }
    li input.rename {
      flex: 1;
    }
    small {
      color: var(--secondary-text-color);
      font-size: 0.8em;
    }
    ul.done .title {
      text-decoration: line-through;
      color: var(--secondary-text-color);
    }
    .done-header {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
    }
    .toast {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-top: 8px;
      padding: 6px 10px;
      border-radius: 6px;
      background: var(--secondary-background-color);
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color);
    }
  `,t([ht({attribute:!1})],Et.prototype,"hass",void 0),t([ht({attribute:!1})],Et.prototype,"config",void 0),t([pt()],Et.prototype,"items",void 0),t([pt()],Et.prototype,"accounts",void 0),t([pt()],Et.prototype,"actingAs",void 0),t([pt()],Et.prototype,"error",void 0),t([pt()],Et.prototype,"editing",void 0),t([pt()],Et.prototype,"toast",void 0);class Pt extends at{constructor(){super(...arguments),this.loading=!1}static getConfigElement(){return document.createElement("recipesage-card-editor")}static getStubConfig(){return{}}setConfig(t){if(!t)throw new Error("Invalid configuration");this.config=t}getCardSize(){return"overview"===this.view?2:8}get view(){return this.config?.view??"overview"}updated(t){"overview"===this.view&&t.has("hass")&&this.hass&&void 0===this.accounts&&!this.loading&&this.loadAccounts()}async loadAccounts(){if(this.hass){this.loading=!0;try{this.accounts=await this.hass.callWS({type:"recipesage/accounts"}),this.error=void 0}catch{this.error="Could not load RecipeSage accounts. Is the integration set up?"}finally{this.loading=!1}}}render(){return this.config?W`
      <ha-card .header=${this.config.title??"RecipeSage"}>
        <div class="content">${this.renderBody()}</div>
      </ha-card>
    `:V}renderBody(){return"recipes"===this.view?W`<recipesage-recipes-view .hass=${this.hass} .config=${this.config}></recipesage-recipes-view>`:"shopping_list"===this.view?W`<recipesage-shopping-list-view .hass=${this.hass} .config=${this.config}></recipesage-shopping-list-view>`:"meal_plan"===this.view?W`<recipesage-meal-plan-view .hass=${this.hass} .config=${this.config}></recipesage-meal-plan-view>`:this.error?W`<p class="error">${this.error}</p>`:void 0===this.accounts?W`<p>Loading…</p>`:0===this.accounts.length?W`<p>No RecipeSage accounts are set up yet.</p>`:W`
      <ul>
        ${this.accounts.map(t=>W`
            <li>
              <span class="name">${t.title}</span>
              <span class="status ${t.loaded?"ok":"problem"}"
                >${t.loaded?"Connected":"Not connected"}</span
              >
            </li>
          `)}
      </ul>
    `}}Pt.styles=n`
    .content {
      padding: 0 16px 16px;
    }
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    li {
      display: flex;
      justify-content: space-between;
      padding: 4px 0;
    }
    .status.ok {
      color: var(--success-color);
    }
    .status.problem,
    .error {
      color: var(--error-color);
    }
  `,t([ht({attribute:!1})],Pt.prototype,"hass",void 0),t([pt()],Pt.prototype,"config",void 0),t([pt()],Pt.prototype,"accounts",void 0),t([pt()],Pt.prototype,"error",void 0),async function(){const t=Date.now()+6e4;for(;!window.customElements.get("home-assistant")&&Date.now()<t;)await new Promise(t=>setTimeout(t,50))}().then(()=>{$t("recipesage-card-editor",mt),$t("recipesage-recipes-view",Ct),$t("recipesage-shopping-list-view",Et),$t("recipesage-meal-plan-view",_t),$t("recipesage-card",Pt)}),window.customCards=window.customCards??[],window.customCards.some(t=>"recipesage-card"===t.type)||window.customCards.push({type:"recipesage-card",name:"RecipeSage",description:"Recipes, shopping lists and meal plans from RecipeSage."});export{Pt as RecipeSageCard};
