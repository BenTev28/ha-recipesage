function t(t,e,s,i){var r,o=arguments.length,n=o<3?e:null===i?i=Object.getOwnPropertyDescriptor(e,s):i;if("object"==typeof Reflect&&"function"==typeof Reflect.decorate)n=Reflect.decorate(t,e,s,i);else for(var a=t.length-1;a>=0;a--)(r=t[a])&&(n=(o<3?r(n):o>3?r(e,s,n):r(e,s))||n);return o>3&&n&&Object.defineProperty(e,s,n),n}"function"==typeof SuppressedError&&SuppressedError;const e=globalThis,s=e.ShadowRoot&&(void 0===e.ShadyCSS||e.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,i=Symbol(),r=new WeakMap;let o=class{constructor(t,e,s){if(this._$cssResult$=!0,s!==i)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o;const e=this.t;if(s&&void 0===t){const s=void 0!==e&&1===e.length;s&&(t=r.get(e)),void 0===t&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),s&&r.set(e,t))}return t}toString(){return this.cssText}};const n=(t,...e)=>{const s=1===t.length?t[0]:e.reduce((e,s,i)=>e+(t=>{if(!0===t._$cssResult$)return t.cssText;if("number"==typeof t)return t;throw Error("Value passed to 'css' function must be a 'css' function result: "+t+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+t[i+1],t[0]);return new o(s,t,i)},a=s?t=>t:t=>t instanceof CSSStyleSheet?(t=>{let e="";for(const s of t.cssRules)e+=s.cssText;return(t=>new o("string"==typeof t?t:t+"",void 0,i))(e)})(t):t,{is:c,defineProperty:h,getOwnPropertyDescriptor:l,getOwnPropertyNames:p,getOwnPropertySymbols:d,getPrototypeOf:u}=Object,$=globalThis,f=$.trustedTypes,g=f?f.emptyScript:"",y=$.reactiveElementPolyfillSupport,m=(t,e)=>t,_={toAttribute(t,e){switch(e){case Boolean:t=t?g:null;break;case Object:case Array:t=null==t?t:JSON.stringify(t)}return t},fromAttribute(t,e){let s=t;switch(e){case Boolean:s=null!==t;break;case Number:s=null===t?null:Number(t);break;case Object:case Array:try{s=JSON.parse(t)}catch(t){s=null}}return s}},v=(t,e)=>!c(t,e),b={attribute:!0,type:String,converter:_,reflect:!1,useDefault:!1,hasChanged:v};Symbol.metadata??=Symbol("metadata"),$.litPropertyMetadata??=new WeakMap;let A=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=b){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){const s=Symbol(),i=this.getPropertyDescriptor(t,s,e);void 0!==i&&h(this.prototype,t,i)}}static getPropertyDescriptor(t,e,s){const{get:i,set:r}=l(this.prototype,t)??{get(){return this[e]},set(t){this[e]=t}};return{get:i,set(e){const o=i?.call(this);r?.call(this,e),this.requestUpdate(t,o,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??b}static _$Ei(){if(this.hasOwnProperty(m("elementProperties")))return;const t=u(this);t.finalize(),void 0!==t.l&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(m("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(m("properties"))){const t=this.properties,e=[...p(t),...d(t)];for(const s of e)this.createProperty(s,t[s])}const t=this[Symbol.metadata];if(null!==t){const e=litPropertyMetadata.get(t);if(void 0!==e)for(const[t,s]of e)this.elementProperties.set(t,s)}this._$Eh=new Map;for(const[t,e]of this.elementProperties){const s=this._$Eu(t,e);void 0!==s&&this._$Eh.set(s,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){const e=[];if(Array.isArray(t)){const s=new Set(t.flat(1/0).reverse());for(const t of s)e.unshift(a(t))}else void 0!==t&&e.push(a(t));return e}static _$Eu(t,e){const s=e.attribute;return!1===s?void 0:"string"==typeof s?s:"string"==typeof t?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),void 0!==this.renderRoot&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){const t=new Map,e=this.constructor.elementProperties;for(const s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){const t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return((t,i)=>{if(s)t.adoptedStyleSheets=i.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(const s of i){const i=document.createElement("style"),r=e.litNonce;void 0!==r&&i.setAttribute("nonce",r),i.textContent=s.cssText,t.appendChild(i)}})(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){const s=this.constructor.elementProperties.get(t),i=this.constructor._$Eu(t,s);if(void 0!==i&&!0===s.reflect){const r=(void 0!==s.converter?.toAttribute?s.converter:_).toAttribute(e,s.type);this._$Em=t,null==r?this.removeAttribute(i):this.setAttribute(i,r),this._$Em=null}}_$AK(t,e){const s=this.constructor,i=s._$Eh.get(t);if(void 0!==i&&this._$Em!==i){const t=s.getPropertyOptions(i),r="function"==typeof t.converter?{fromAttribute:t.converter}:void 0!==t.converter?.fromAttribute?t.converter:_;this._$Em=i;const o=r.fromAttribute(e,t.type);this[i]=o??this._$Ej?.get(i)??o,this._$Em=null}}requestUpdate(t,e,s,i=!1,r){if(void 0!==t){const o=this.constructor;if(!1===i&&(r=this[t]),s??=o.getPropertyOptions(t),!((s.hasChanged??v)(r,e)||s.useDefault&&s.reflect&&r===this._$Ej?.get(t)&&!this.hasAttribute(o._$Eu(t,s))))return;this.C(t,e,s)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:i,wrapped:r},o){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,o??e??this[t]),!0!==r||void 0!==o)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),!0===i&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}const t=this.scheduleUpdate();return null!=t&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(const[t,e]of this._$Ep)this[t]=e;this._$Ep=void 0}const t=this.constructor.elementProperties;if(t.size>0)for(const[e,s]of t){const{wrapped:t}=s,i=this[e];!0!==t||this._$AL.has(e)||void 0===i||this.C(e,void 0,s,i)}}let t=!1;const e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(e){throw t=!1,this._$EM(),e}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(t){}firstUpdated(t){}};A.elementStyles=[],A.shadowRootOptions={mode:"open"},A[m("elementProperties")]=new Map,A[m("finalized")]=new Map,y?.({ReactiveElement:A}),($.reactiveElementVersions??=[]).push("2.1.2");const w=globalThis,S=t=>t,E=w.trustedTypes,x=E?E.createPolicy("lit-html",{createHTML:t=>t}):void 0,C="$lit$",P=`lit$${Math.random().toFixed(9).slice(2)}$`,O="?"+P,U=`<${O}>`,R=document,T=()=>R.createComment(""),M=t=>null===t||"object"!=typeof t&&"function"!=typeof t,N=Array.isArray,H="[ \t\n\f\r]",k=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,L=/-->/g,j=/>/g,D=RegExp(`>|${H}(?:([^\\s"'>=/]+)(${H}*=${H}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),q=/'/g,z=/"/g,I=/^(?:script|style|textarea|title)$/i,B=(t=>(e,...s)=>({_$litType$:t,strings:e,values:s}))(1),W=Symbol.for("lit-noChange"),V=Symbol.for("lit-nothing"),F=new WeakMap,J=R.createTreeWalker(R,129);function K(t,e){if(!N(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==x?x.createHTML(e):e}const Q=(t,e)=>{const s=t.length-1,i=[];let r,o=2===e?"<svg>":3===e?"<math>":"",n=k;for(let e=0;e<s;e++){const s=t[e];let a,c,h=-1,l=0;for(;l<s.length&&(n.lastIndex=l,c=n.exec(s),null!==c);)l=n.lastIndex,n===k?"!--"===c[1]?n=L:void 0!==c[1]?n=j:void 0!==c[2]?(I.test(c[2])&&(r=RegExp("</"+c[2],"g")),n=D):void 0!==c[3]&&(n=D):n===D?">"===c[0]?(n=r??k,h=-1):void 0===c[1]?h=-2:(h=n.lastIndex-c[2].length,a=c[1],n=void 0===c[3]?D:'"'===c[3]?z:q):n===z||n===q?n=D:n===L||n===j?n=k:(n=D,r=void 0);const p=n===D&&t[e+1].startsWith("/>")?" ":"";o+=n===k?s+U:h>=0?(i.push(a),s.slice(0,h)+C+s.slice(h)+P+p):s+P+(-2===h?e:p)}return[K(t,o+(t[s]||"<?>")+(2===e?"</svg>":3===e?"</math>":"")),i]};class Z{constructor({strings:t,_$litType$:e},s){let i;this.parts=[];let r=0,o=0;const n=t.length-1,a=this.parts,[c,h]=Q(t,e);if(this.el=Z.createElement(c,s),J.currentNode=this.el.content,2===e||3===e){const t=this.el.content.firstChild;t.replaceWith(...t.childNodes)}for(;null!==(i=J.nextNode())&&a.length<n;){if(1===i.nodeType){if(i.hasAttributes())for(const t of i.getAttributeNames())if(t.endsWith(C)){const e=h[o++],s=i.getAttribute(t).split(P),n=/([.?@])?(.*)/.exec(e);a.push({type:1,index:r,name:n[2],strings:s,ctor:"."===n[1]?et:"?"===n[1]?st:"@"===n[1]?it:tt}),i.removeAttribute(t)}else t.startsWith(P)&&(a.push({type:6,index:r}),i.removeAttribute(t));if(I.test(i.tagName)){const t=i.textContent.split(P),e=t.length-1;if(e>0){i.textContent=E?E.emptyScript:"";for(let s=0;s<e;s++)i.append(t[s],T()),J.nextNode(),a.push({type:2,index:++r});i.append(t[e],T())}}}else if(8===i.nodeType)if(i.data===O)a.push({type:2,index:r});else{let t=-1;for(;-1!==(t=i.data.indexOf(P,t+1));)a.push({type:7,index:r}),t+=P.length-1}r++}}static createElement(t,e){const s=R.createElement("template");return s.innerHTML=t,s}}function G(t,e,s=t,i){if(e===W)return e;let r=void 0!==i?s._$Co?.[i]:s._$Cl;const o=M(e)?void 0:e._$litDirective$;return r?.constructor!==o&&(r?._$AO?.(!1),void 0===o?r=void 0:(r=new o(t),r._$AT(t,s,i)),void 0!==i?(s._$Co??=[])[i]=r:s._$Cl=r),void 0!==r&&(e=G(t,r._$AS(t,e.values),r,i)),e}class X{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){const{el:{content:e},parts:s}=this._$AD,i=(t?.creationScope??R).importNode(e,!0);J.currentNode=i;let r=J.nextNode(),o=0,n=0,a=s[0];for(;void 0!==a;){if(o===a.index){let e;2===a.type?e=new Y(r,r.nextSibling,this,t):1===a.type?e=new a.ctor(r,a.name,a.strings,this,t):6===a.type&&(e=new rt(r,this,t)),this._$AV.push(e),a=s[++n]}o!==a?.index&&(r=J.nextNode(),o++)}return J.currentNode=R,i}p(t){let e=0;for(const s of this._$AV)void 0!==s&&(void 0!==s.strings?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}}class Y{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,i){this.type=2,this._$AH=V,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=i,this._$Cv=i?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode;const e=this._$AM;return void 0!==e&&11===t?.nodeType&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=G(this,t,e),M(t)?t===V||null==t||""===t?(this._$AH!==V&&this._$AR(),this._$AH=V):t!==this._$AH&&t!==W&&this._(t):void 0!==t._$litType$?this.$(t):void 0!==t.nodeType?this.T(t):(t=>N(t)||"function"==typeof t?.[Symbol.iterator])(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==V&&M(this._$AH)?this._$AA.nextSibling.data=t:this.T(R.createTextNode(t)),this._$AH=t}$(t){const{values:e,_$litType$:s}=t,i="number"==typeof s?this._$AC(t):(void 0===s.el&&(s.el=Z.createElement(K(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===i)this._$AH.p(e);else{const t=new X(i,this),s=t.u(this.options);t.p(e),this.T(s),this._$AH=t}}_$AC(t){let e=F.get(t.strings);return void 0===e&&F.set(t.strings,e=new Z(t)),e}k(t){N(this._$AH)||(this._$AH=[],this._$AR());const e=this._$AH;let s,i=0;for(const r of t)i===e.length?e.push(s=new Y(this.O(T()),this.O(T()),this,this.options)):s=e[i],s._$AI(r),i++;i<e.length&&(this._$AR(s&&s._$AB.nextSibling,i),e.length=i)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){const e=S(t).nextSibling;S(t).remove(),t=e}}setConnected(t){void 0===this._$AM&&(this._$Cv=t,this._$AP?.(t))}}class tt{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,i,r){this.type=1,this._$AH=V,this._$AN=void 0,this.element=t,this.name=e,this._$AM=i,this.options=r,s.length>2||""!==s[0]||""!==s[1]?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=V}_$AI(t,e=this,s,i){const r=this.strings;let o=!1;if(void 0===r)t=G(this,t,e,0),o=!M(t)||t!==this._$AH&&t!==W,o&&(this._$AH=t);else{const i=t;let n,a;for(t=r[0],n=0;n<r.length-1;n++)a=G(this,i[s+n],e,n),a===W&&(a=this._$AH[n]),o||=!M(a)||a!==this._$AH[n],a===V?t=V:t!==V&&(t+=(a??"")+r[n+1]),this._$AH[n]=a}o&&!i&&this.j(t)}j(t){t===V?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}}class et extends tt{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===V?void 0:t}}class st extends tt{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==V)}}class it extends tt{constructor(t,e,s,i,r){super(t,e,s,i,r),this.type=5}_$AI(t,e=this){if((t=G(this,t,e,0)??V)===W)return;const s=this._$AH,i=t===V&&s!==V||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,r=t!==V&&(s===V||i);i&&this.element.removeEventListener(this.name,this,s),r&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){"function"==typeof this._$AH?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}}class rt{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){G(this,t)}}const ot=w.litHtmlPolyfillSupport;ot?.(Z,Y),(w.litHtmlVersions??=[]).push("3.3.3");const nt=globalThis;class at extends A{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){const t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){const e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=((t,e,s)=>{const i=s?.renderBefore??e;let r=i._$litPart$;if(void 0===r){const t=s?.renderBefore??null;i._$litPart$=r=new Y(e.insertBefore(T(),t),t,void 0,s??{})}return r._$AI(t),r})(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return W}}at._$litElement$=!0,at.finalized=!0,nt.litElementHydrateSupport?.({LitElement:at});const ct=nt.litElementPolyfillSupport;ct?.({LitElement:at}),(nt.litElementVersions??=[]).push("4.2.2");const ht={attribute:!0,type:String,converter:_,reflect:!1,hasChanged:v},lt=(t=ht,e,s)=>{const{kind:i,metadata:r}=s;let o=globalThis.litPropertyMetadata.get(r);if(void 0===o&&globalThis.litPropertyMetadata.set(r,o=new Map),"setter"===i&&((t=Object.create(t)).wrapped=!0),o.set(s.name,t),"accessor"===i){const{name:i}=s;return{set(s){const r=e.get.call(this);e.set.call(this,s),this.requestUpdate(i,r,t,!0,s)},init(e){return void 0!==e&&this.C(i,void 0,t,e),e}}}if("setter"===i){const{name:i}=s;return function(s){const r=this[i];e.call(this,s),this.requestUpdate(i,r,t,!0,s)}}throw Error("Unsupported decorator location: "+i)};function pt(t){return(e,s)=>"object"==typeof s?lt(t,e,s):((t,e,s)=>{const i=e.hasOwnProperty(s);return e.constructor.createProperty(s,t),i?Object.getOwnPropertyDescriptor(e,s):void 0})(t,e,s)}function dt(t){return pt({...t,state:!0,attribute:!1})}const ut={title:"Title",view:"Show",entry_id:"Account",label:"Start with label"};class $t extends at{setConfig(t){this.config=t}render(){return this.config?B`
      <ha-form
        .hass=${this.hass}
        .data=${{view:"overview",...this.config}}
        .schema=${function(t){const e=[{name:"title",selector:{text:{}}},{name:"view",selector:{select:{mode:"dropdown",options:[{value:"overview",label:"Connected accounts"},{value:"recipes",label:"Recipes"}]}}}];return"recipes"===(t.view??"overview")&&e.push({name:"entry_id",selector:{config_entry:{integration:"recipesage"}}},{name:"label",selector:{text:{}}}),e}(this.config)}
        .computeLabel=${t=>ut[t.name]??t.name}
        @value-changed=${this.valueChanged}
      ></ha-form>
    `:B``}valueChanged(t){const e={...t.detail.value};for(const t of Object.keys(e))""!==e[t]&&void 0!==e[t]||delete e[t];"overview"===e.view&&delete e.view,this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:e},bubbles:!0,composed:!0}))}}t([pt({attribute:!1})],$t.prototype,"hass",void 0),t([dt()],$t.prototype,"config",void 0);function ft(t,e){window.customElements.get(t)||window.customElements.define(t,e)}const gt="mine";function yt(t){const e=/^\[(.+)\]$/.exec(t.trim());return e?e[1]:void 0}class mt extends at{constructor(){super(...arguments),this.source=gt,this.label="",this.query="",this.busy=!1,this.started=!1,this.request=0}updated(t){(t.has("hass")||t.has("config"))&&this.hass&&this.config&&!this.started&&(this.started=!0,this.source=this.config.source??gt,this.label=this.config.label??"",this.load())}get entryId(){return this.config?.entry_id||this.sources?.entry_id}async load(){if(this.hass)try{this.sources=await this.hass.callWS({type:"recipesage/recipes/sources",...this.config?.entry_id?{entry_id:this.config.entry_id}:{}}),await this.loadList()}catch(t){this.error=_t(t,"Could not load recipes.")}}async loadList(){if(!this.hass)return;const t=++this.request;this.busy=!0;try{const e=await this.hass.callWS({type:"recipesage/recipes/list",entry_id:this.entryId,source:this.source,...this.label?{label:this.label}:{},...this.query?{query:this.query}:{}});t===this.request&&(this.list=e,this.error=void 0)}catch(e){t===this.request&&(this.error=_t(e,"Could not load recipes."))}finally{t===this.request&&(this.busy=!1)}}async open(t){if(this.hass){this.busy=!0;try{this.recipe=await this.hass.callWS({type:"recipesage/recipes/get",entry_id:this.entryId,recipe_id:t}),this.error=void 0}catch(t){this.error=_t(t,"Could not open that recipe.")}finally{this.busy=!1}}}onSource(t){this.source=t.target.value,this.label="",this.loadList()}onLabel(t){this.label=t.target.value,this.loadList()}onQuery(t){this.query=t.target.value,clearTimeout(this.searchTimer),this.searchTimer=setTimeout(()=>{this.loadList()},250)}get labelOptions(){if(this.source===gt)return this.sources?.labels??[];const t=new Set;for(const e of this.list?.recipes??[])e.labels.forEach(e=>t.add(e));return this.label&&t.add(this.label),[...t].sort((t,e)=>t.localeCompare(e))}render(){return this.recipe?this.renderRecipe(this.recipe):B`
      <div class="filters">
        ${this.sources&&this.sources.friends.length?B`<select aria-label="Whose recipes" @change=${this.onSource}>
              <option value=${gt} ?selected=${this.source===gt}>My recipes</option>
              ${this.sources.friends.map(t=>B`<option value=${t.id} ?selected=${this.source===t.id}>${t.name}</option>`)}
            </select>`:V}
        <select aria-label="Label" @change=${this.onLabel}>
          <option value="" ?selected=${!this.label}>All labels</option>
          ${this.labelOptions.map(t=>B`<option value=${t} ?selected=${this.label===t}>${t}</option>`)}
        </select>
        <input type="search" placeholder="Search titles" aria-label="Search titles" .value=${this.query} @input=${this.onQuery} />
      </div>
      ${this.error?B`<p class="error">${this.error}</p>`:V}
      ${this.renderList()}
    `}renderList(){if(!this.list)return B`<p class="muted">Loading…</p>`;if(0===this.list.recipes.length)return B`<p class="muted">No recipes match.</p>`;const t=this.list.total-this.list.recipes.length;return B`
      <ul class="recipes">
        ${this.list.recipes.map(t=>B`
            <li>
              <button @click=${()=>{this.open(t.id)}}>
                <span class="title">${t.title}</span>
                ${t.labels.length?B`<span class="labels">${t.labels.join(" · ")}</span>`:V}
              </button>
            </li>
          `)}
      </ul>
      ${t>0?B`<p class="muted">${t} more. Search or pick a label to narrow the list.</p>`:V}
    `}renderRecipe(t){const e=[t.servings&&`Serves: ${t.servings}`,t.active_time&&`Active: ${t.active_time}`,t.total_time&&`Total: ${t.total_time}`].filter(Boolean);return B`
      <button class="back" @click=${()=>this.recipe=void 0}>← All recipes</button>
      <h2>${t.title}</h2>
      ${t.owner_name&&this.source!==gt?B`<p class="muted">From ${t.owner_name}</p>`:V}
      ${t.description?B`<p>${t.description}</p>`:V}
      ${e.length?B`<p class="facts">${e.join(" · ")}</p>`:V}
      ${t.labels.length?B`<p class="labels">${t.labels.join(" · ")}</p>`:V}
      ${t.ingredients.length?B`<h3>Ingredients</h3>
            <ul class="ingredients">
              ${t.ingredients.map(t=>{const e=yt(t);return e?B`<li class="section">${e}</li>`:B`<li>${t}</li>`})}
            </ul>`:V}
      ${t.instructions.length?B`<h3>Directions</h3>${this.renderSteps(t.instructions)}`:V}
      ${t.notes?B`<h3>Notes</h3><p class="notes">${t.notes}</p>`:V}
      ${t.source||t.source_url?B`<p class="muted">Source: ${t.source||t.source_url}</p>`:V}
    `}renderSteps(t){const e=[{steps:[]}];for(const s of t){const t=yt(s);t?e.push({header:t,steps:[]}):e[e.length-1].steps.push(s)}return e.filter(t=>t.header||t.steps.length).map(t=>B`
          ${t.header?B`<h4>${t.header}</h4>`:V}
          <ol class="steps">
            ${t.steps.map(t=>B`<li>${t}</li>`)}
          </ol>
        `)}}function _t(t,e){const s=t?.message;return s?`${e} (${s})`:e}mt.styles=n`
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
  `,t([pt({attribute:!1})],mt.prototype,"hass",void 0),t([pt({attribute:!1})],mt.prototype,"config",void 0),t([dt()],mt.prototype,"sources",void 0),t([dt()],mt.prototype,"list",void 0),t([dt()],mt.prototype,"recipe",void 0),t([dt()],mt.prototype,"source",void 0),t([dt()],mt.prototype,"label",void 0),t([dt()],mt.prototype,"query",void 0),t([dt()],mt.prototype,"error",void 0),t([dt()],mt.prototype,"busy",void 0);class vt extends at{constructor(){super(...arguments),this.loading=!1}static getConfigElement(){return document.createElement("recipesage-card-editor")}static getStubConfig(){return{}}setConfig(t){if(!t)throw new Error("Invalid configuration");this.config=t}getCardSize(){return"recipes"===this.view?8:2}get view(){return this.config?.view??"overview"}updated(t){"overview"===this.view&&t.has("hass")&&this.hass&&void 0===this.accounts&&!this.loading&&this.loadAccounts()}async loadAccounts(){if(this.hass){this.loading=!0;try{this.accounts=await this.hass.callWS({type:"recipesage/accounts"}),this.error=void 0}catch{this.error="Could not load RecipeSage accounts. Is the integration set up?"}finally{this.loading=!1}}}render(){return this.config?B`
      <ha-card .header=${this.config.title??"RecipeSage"}>
        <div class="content">${this.renderBody()}</div>
      </ha-card>
    `:V}renderBody(){return"recipes"===this.view?B`<recipesage-recipes-view .hass=${this.hass} .config=${this.config}></recipesage-recipes-view>`:this.error?B`<p class="error">${this.error}</p>`:void 0===this.accounts?B`<p>Loading…</p>`:0===this.accounts.length?B`<p>No RecipeSage accounts are set up yet.</p>`:B`
      <ul>
        ${this.accounts.map(t=>B`
            <li>
              <span class="name">${t.title}</span>
              <span class="status ${t.loaded?"ok":"problem"}"
                >${t.loaded?"Connected":"Not connected"}</span
              >
            </li>
          `)}
      </ul>
    `}}vt.styles=n`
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
  `,t([pt({attribute:!1})],vt.prototype,"hass",void 0),t([dt()],vt.prototype,"config",void 0),t([dt()],vt.prototype,"accounts",void 0),t([dt()],vt.prototype,"error",void 0),async function(){const t=Date.now()+6e4;for(;!window.customElements.get("home-assistant")&&Date.now()<t;)await new Promise(t=>setTimeout(t,50))}().then(()=>{ft("recipesage-card-editor",$t),ft("recipesage-recipes-view",mt),ft("recipesage-card",vt)}),window.customCards=window.customCards??[],window.customCards.some(t=>"recipesage-card"===t.type)||window.customCards.push({type:"recipesage-card",name:"RecipeSage",description:"Recipes, shopping lists and meal plans from RecipeSage."});export{vt as RecipeSageCard};
