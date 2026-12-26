
var QRCode;!function(){function a(a){this.mode=c.MODE_8BIT_BYTE,this.data=a,this.parsedData=[];for(var b=[],d=0,e=this.data.length;e>d;d++){var f=this.data.charCodeAt(d);f>65536?(b[0]=240|(1835008&f)>>>18,b[1]=128|(258048&f)>>>12,b[2]=128|(4032&f)>>>6,b[3]=128|63&f):f>2048?(b[0]=224|(61440&f)>>>12,b[1]=128|(4032&f)>>>6,b[2]=128|63&f):f>128?(b[0]=192|(1984&f)>>>6,b[1]=128|63&f):b[0]=f,this.parsedData=this.parsedData.concat(b)}this.parsedData.length!=this.data.length&&(this.parsedData.unshift(191),this.parsedData.unshift(187),this.parsedData.unshift(239))}function b(a,b){this.typeNumber=a,this.errorCorrectLevel=b,this.modules=null,this.moduleCount=0,this.dataCache=null,this.dataList=[]}function i(a,b){if(void 0==a.length)throw new Error(a.length+"/"+b);for(var c=0;c<a.length&&0==a[c];)c++;this.num=new Array(a.length-c+b);for(var d=0;d<a.length-c;d++)this.num[d]=a[d+c]}function j(a,b){this.totalCount=a,this.dataCount=b}function k(){this.buffer=[],this.length=0}function m(){return"undefined"!=typeof CanvasRenderingContext2D}function n(){var a=!1,b=navigator.userAgent;return/android/i.test(b)&&(a=!0,aMat=b.toString().match(/android ([0-9]\.[0-9])/i),aMat&&aMat[1]&&(a=parseFloat(aMat[1]))),a}function r(a,b){for(var c=1,e=s(a),f=0,g=l.length;g>=f;f++){var h=0;switch(b){case d.L:h=l[f][0];break;case d.M:h=l[f][1];break;case d.Q:h=l[f][2];break;case d.H:h=l[f][3]}if(h>=e)break;c++}if(c>l.length)throw new Error("Too long data");return c}function s(a){var b=encodeURI(a).toString().replace(/\%[0-9a-fA-F]{2}/g,"a");return b.length+(b.length!=a?3:0)}a.prototype={getLength:function(){return this.parsedData.length},write:function(a){for(var b=0,c=this.parsedData.length;c>b;b++)a.put(this.parsedData[b],8)}},b.prototype={addData:function(b){var c=new a(b);this.dataList.push(c),this.dataCache=null},isDark:function(a,b){if(0>a||this.moduleCount<=a||0>b||this.moduleCount<=b)throw new Error(a+","+b);return this.modules[a][b]},getModuleCount:function(){return this.moduleCount},make:function(){this.makeImpl(!1,this.getBestMaskPattern())},makeImpl:function(a,c){this.moduleCount=4*this.typeNumber+17,this.modules=new Array(this.moduleCount);for(var d=0;d<this.moduleCount;d++){this.modules[d]=new Array(this.moduleCount);for(var e=0;e<this.moduleCount;e++)this.modules[d][e]=null}this.setupPositionProbePattern(0,0),this.setupPositionProbePattern(this.moduleCount-7,0),this.setupPositionProbePattern(0,this.moduleCount-7),this.setupPositionAdjustPattern(),this.setupTimingPattern(),this.setupTypeInfo(a,c),this.typeNumber>=7&&this.setupTypeNumber(a),null==this.dataCache&&(this.dataCache=b.createData(this.typeNumber,this.errorCorrectLevel,this.dataList)),this.mapData(this.dataCache,c)},setupPositionProbePattern:function(a,b){for(var c=-1;7>=c;c++)if(!(-1>=a+c||this.moduleCount<=a+c))for(var d=-1;7>=d;d++)-1>=b+d||this.moduleCount<=b+d||(this.modules[a+c][b+d]=c>=0&&6>=c&&(0==d||6==d)||d>=0&&6>=d&&(0==c||6==c)||c>=2&&4>=c&&d>=2&&4>=d?!0:!1)},getBestMaskPattern:function(){for(var a=0,b=0,c=0;8>c;c++){this.makeImpl(!0,c);var d=f.getLostPoint(this);(0==c||a>d)&&(a=d,b=c)}return b},createMovieClip:function(a,b,c){var d=a.createEmptyMovieClip(b,c),e=1;this.make();for(var f=0;f<this.modules.length;f++)for(var g=f*e,h=0;h<this.modules[f].length;h++){var i=h*e,j=this.modules[f][h];j&&(d.beginFill(0,100),d.moveTo(i,g),d.lineTo(i+e,g),d.lineTo(i+e,g+e),d.lineTo(i,g+e),d.endFill())}return d},setupTimingPattern:function(){for(var a=8;a<this.moduleCount-8;a++)null==this.modules[a][6]&&(this.modules[a][6]=0==a%2);for(var b=8;b<this.moduleCount-8;b++)null==this.modules[6][b]&&(this.modules[6][b]=0==b%2)},setupPositionAdjustPattern:function(){for(var a=f.getPatternPosition(this.typeNumber),b=0;b<a.length;b++)for(var c=0;c<a.length;c++){var d=a[b],e=a[c];if(null==this.modules[d][e])for(var g=-2;2>=g;g++)for(var h=-2;2>=h;h++)this.modules[d+g][e+h]=-2==g||2==g||-2==h||2==h||0==g&&0==h?!0:!1}},setupTypeNumber:function(a){for(var b=f.getBCHTypeNumber(this.typeNumber),c=0;18>c;c++){var d=!a&&1==(1&b>>c);this.modules[Math.floor(c/3)][c%3+this.moduleCount-8-3]=d}for(var c=0;18>c;c++){var d=!a&&1==(1&b>>c);this.modules[c%3+this.moduleCount-8-3][Math.floor(c/3)]=d}},setupTypeInfo:function(a,b){for(var c=this.errorCorrectLevel<<3|b,d=f.getBCHTypeInfo(c),e=0;15>e;e++){var g=!a&&1==(1&d>>e);6>e?this.modules[e][8]=g:8>e?this.modules[e+1][8]=g:this.modules[this.moduleCount-15+e][8]=g}for(var e=0;15>e;e++){var g=!a&&1==(1&d>>e);8>e?this.modules[8][this.moduleCount-e-1]=g:9>e?this.modules[8][15-e-1+1]=g:this.modules[8][15-e-1]=g}this.modules[this.moduleCount-8][8]=!a},mapData:function(a,b){for(var c=-1,d=this.moduleCount-1,e=7,g=0,h=this.moduleCount-1;h>0;h-=2)for(6==h&&h--;;){for(var i=0;2>i;i++)if(null==this.modules[d][h-i]){var j=!1;g<a.length&&(j=1==(1&a[g]>>>e));var k=f.getMask(b,d,h-i);k&&(j=!j),this.modules[d][h-i]=j,e--,-1==e&&(g++,e=7)}if(d+=c,0>d||this.moduleCount<=d){d-=c,c=-c;break}}}},b.PAD0=236,b.PAD1=17,b.createData=function(a,c,d){for(var e=j.getRSBlocks(a,c),g=new k,h=0;h<d.length;h++){var i=d[h];g.put(i.mode,4),g.put(i.getLength(),f.getLengthInBits(i.mode,a)),i.write(g)}for(var l=0,h=0;h<e.length;h++)l+=e[h].dataCount;if(g.getLengthInBits()>8*l)throw new Error("code length overflow. ("+g.getLengthInBits()+">"+8*l+")");for(g.getLengthInBits()+4<=8*l&&g.put(0,4);0!=g.getLengthInBits()%8;)g.putBit(!1);for(;;){if(g.getLengthInBits()>=8*l)break;if(g.put(b.PAD0,8),g.getLengthInBits()>=8*l)break;g.put(b.PAD1,8)}return b.createBytes(g,e)},b.createBytes=function(a,b){for(var c=0,d=0,e=0,g=new Array(b.length),h=new Array(b.length),j=0;j<b.length;j++){var k=b[j].dataCount,l=b[j].totalCount-k;d=Math.max(d,k),e=Math.max(e,l),g[j]=new Array(k);for(var m=0;m<g[j].length;m++)g[j][m]=255&a.buffer[m+c];c+=k;var n=f.getErrorCorrectPolynomial(l),o=new i(g[j],n.getLength()-1),p=o.mod(n);h[j]=new Array(n.getLength()-1);for(var m=0;m<h[j].length;m++){var q=m+p.getLength()-h[j].length;h[j][m]=q>=0?p.get(q):0}}for(var r=0,m=0;m<b.length;m++)r+=b[m].totalCount;for(var s=new Array(r),t=0,m=0;d>m;m++)for(var j=0;j<b.length;j++)m<g[j].length&&(s[t++]=g[j][m]);for(var m=0;e>m;m++)for(var j=0;j<b.length;j++)m<h[j].length&&(s[t++]=h[j][m]);return s};for(var c={MODE_NUMBER:1,MODE_ALPHA_NUM:2,MODE_8BIT_BYTE:4,MODE_KANJI:8},d={L:1,M:0,Q:3,H:2},e={PATTERN000:0,PATTERN001:1,PATTERN010:2,PATTERN011:3,PATTERN100:4,PATTERN101:5,PATTERN110:6,PATTERN111:7},f={PATTERN_POSITION_TABLE:[[],[6,18],[6,22],[6,26],[6,30],[6,34],[6,22,38],[6,24,42],[6,26,46],[6,28,50],[6,30,54],[6,32,58],[6,34,62],[6,26,46,66],[6,26,48,70],[6,26,50,74],[6,30,54,78],[6,30,56,82],[6,30,58,86],[6,34,62,90],[6,28,50,72,94],[6,26,50,74,98],[6,30,54,78,102],[6,28,54,80,106],[6,32,58,84,110],[6,30,58,86,114],[6,34,62,90,118],[6,26,50,74,98,122],[6,30,54,78,102,126],[6,26,52,78,104,130],[6,30,56,82,108,134],[6,34,60,86,112,138],[6,30,58,86,114,142],[6,34,62,90,118,146],[6,30,54,78,102,126,150],[6,24,50,76,102,128,154],[6,28,54,80,106,132,158],[6,32,58,84,110,136,162],[6,26,54,82,110,138,166],[6,30,58,86,114,142,170]],G15:1335,G18:7973,G15_MASK:21522,getBCHTypeInfo:function(a){for(var b=a<<10;f.getBCHDigit(b)-f.getBCHDigit(f.G15)>=0;)b^=f.G15<<f.getBCHDigit(b)-f.getBCHDigit(f.G15);return(a<<10|b)^f.G15_MASK},getBCHTypeNumber:function(a){for(var b=a<<12;f.getBCHDigit(b)-f.getBCHDigit(f.G18)>=0;)b^=f.G18<<f.getBCHDigit(b)-f.getBCHDigit(f.G18);return a<<12|b},getBCHDigit:function(a){for(var b=0;0!=a;)b++,a>>>=1;return b},getPatternPosition:function(a){return f.PATTERN_POSITION_TABLE[a-1]},getMask:function(a,b,c){switch(a){case e.PATTERN000:return 0==(b+c)%2;case e.PATTERN001:return 0==b%2;case e.PATTERN010:return 0==c%3;case e.PATTERN011:return 0==(b+c)%3;case e.PATTERN100:return 0==(Math.floor(b/2)+Math.floor(c/3))%2;case e.PATTERN101:return 0==b*c%2+b*c%3;case e.PATTERN110:return 0==(b*c%2+b*c%3)%2;case e.PATTERN111:return 0==(b*c%3+(b+c)%2)%2;default:throw new Error("bad maskPattern:"+a)}},getErrorCorrectPolynomial:function(a){for(var b=new i([1],0),c=0;a>c;c++)b=b.multiply(new i([1,g.gexp(c)],0));return b},getLengthInBits:function(a,b){if(b>=1&&10>b)switch(a){case c.MODE_NUMBER:return 10;case c.MODE_ALPHA_NUM:return 9;case c.MODE_8BIT_BYTE:return 8;case c.MODE_KANJI:return 8;default:throw new Error("mode:"+a)}else if(27>b)switch(a){case c.MODE_NUMBER:return 12;case c.MODE_ALPHA_NUM:return 11;case c.MODE_8BIT_BYTE:return 16;case c.MODE_KANJI:return 10;default:throw new Error("mode:"+a)}else{if(!(41>b))throw new Error("type:"+b);switch(a){case c.MODE_NUMBER:return 14;case c.MODE_ALPHA_NUM:return 13;case c.MODE_8BIT_BYTE:return 16;case c.MODE_KANJI:return 12;default:throw new Error("mode:"+a)}}},getLostPoint:function(a){for(var b=a.getModuleCount(),c=0,d=0;b>d;d++)for(var e=0;b>e;e++){for(var f=0,g=a.isDark(d,e),h=-1;1>=h;h++)if(!(0>d+h||d+h>=b))for(var i=-1;1>=i;i++)0>e+i||e+i>=b||(0!=h||0!=i)&&g==a.isDark(d+h,e+i)&&f++;f>5&&(c+=3+f-5)}for(var d=0;b-1>d;d++)for(var e=0;b-1>e;e++){var j=0;a.isDark(d,e)&&j++,a.isDark(d+1,e)&&j++,a.isDark(d,e+1)&&j++,a.isDark(d+1,e+1)&&j++,(0==j||4==j)&&(c+=3)}for(var d=0;b>d;d++)for(var e=0;b-6>e;e++)a.isDark(d,e)&&!a.isDark(d,e+1)&&a.isDark(d,e+2)&&a.isDark(d,e+3)&&a.isDark(d,e+4)&&!a.isDark(d,e+5)&&a.isDark(d,e+6)&&(c+=40);for(var e=0;b>e;e++)for(var d=0;b-6>d;d++)a.isDark(d,e)&&!a.isDark(d+1,e)&&a.isDark(d+2,e)&&a.isDark(d+3,e)&&a.isDark(d+4,e)&&!a.isDark(d+5,e)&&a.isDark(d+6,e)&&(c+=40);for(var k=0,e=0;b>e;e++)for(var d=0;b>d;d++)a.isDark(d,e)&&k++;var l=Math.abs(100*k/b/b-50)/5;return c+=10*l}},g={glog:function(a){if(1>a)throw new Error("glog("+a+")");return g.LOG_TABLE[a]},gexp:function(a){for(;0>a;)a+=255;for(;a>=256;)a-=255;return g.EXP_TABLE[a]},EXP_TABLE:new Array(256),LOG_TABLE:new Array(256)},h=0;8>h;h++)g.EXP_TABLE[h]=1<<h;for(var h=8;256>h;h++)g.EXP_TABLE[h]=g.EXP_TABLE[h-4]^g.EXP_TABLE[h-5]^g.EXP_TABLE[h-6]^g.EXP_TABLE[h-8];for(var h=0;255>h;h++)g.LOG_TABLE[g.EXP_TABLE[h]]=h;i.prototype={get:function(a){return this.num[a]},getLength:function(){return this.num.length},multiply:function(a){for(var b=new Array(this.getLength()+a.getLength()-1),c=0;c<this.getLength();c++)for(var d=0;d<a.getLength();d++)b[c+d]^=g.gexp(g.glog(this.get(c))+g.glog(a.get(d)));return new i(b,0)},mod:function(a){if(this.getLength()-a.getLength()<0)return this;for(var b=g.glog(this.get(0))-g.glog(a.get(0)),c=new Array(this.getLength()),d=0;d<this.getLength();d++)c[d]=this.get(d);for(var d=0;d<a.getLength();d++)c[d]^=g.gexp(g.glog(a.get(d))+b);return new i(c,0).mod(a)}},j.RS_BLOCK_TABLE=[[1,26,19],[1,26,16],[1,26,13],[1,26,9],[1,44,34],[1,44,28],[1,44,22],[1,44,16],[1,70,55],[1,70,44],[2,35,17],[2,35,13],[1,100,80],[2,50,32],[2,50,24],[4,25,9],[1,134,108],[2,67,43],[2,33,15,2,34,16],[2,33,11,2,34,12],[2,86,68],[4,43,27],[4,43,19],[4,43,15],[2,98,78],[4,49,31],[2,32,14,4,33,15],[4,39,13,1,40,14],[2,121,97],[2,60,38,2,61,39],[4,40,18,2,41,19],[4,40,14,2,41,15],[2,146,116],[3,58,36,2,59,37],[4,36,16,4,37,17],[4,36,12,4,37,13],[2,86,68,2,87,69],[4,69,43,1,70,44],[6,43,19,2,44,20],[6,43,15,2,44,16],[4,101,81],[1,80,50,4,81,51],[4,50,22,4,51,23],[3,36,12,8,37,13],[2,116,92,2,117,93],[6,58,36,2,59,37],[4,46,20,6,47,21],[7,42,14,4,43,15],[4,133,107],[8,59,37,1,60,38],[8,44,20,4,45,21],[12,33,11,4,34,12],[3,145,115,1,146,116],[4,64,40,5,65,41],[11,36,16,5,37,17],[11,36,12,5,37,13],[5,109,87,1,110,88],[5,65,41,5,66,42],[5,54,24,7,55,25],[11,36,12],[5,122,98,1,123,99],[7,73,45,3,74,46],[15,43,19,2,44,20],[3,45,15,13,46,16],[1,135,107,5,136,108],[10,74,46,1,75,47],[1,50,22,15,51,23],[2,42,14,17,43,15],[5,150,120,1,151,121],[9,69,43,4,70,44],[17,50,22,1,51,23],[2,42,14,19,43,15],[3,141,113,4,142,114],[3,70,44,11,71,45],[17,47,21,4,48,22],[9,39,13,16,40,14],[3,135,107,5,136,108],[3,67,41,13,68,42],[15,54,24,5,55,25],[15,43,15,10,44,16],[4,144,116,4,145,117],[17,68,42],[17,50,22,6,51,23],[19,46,16,6,47,17],[2,139,111,7,140,112],[17,74,46],[7,54,24,16,55,25],[34,37,13],[4,151,121,5,152,122],[4,75,47,14,76,48],[11,54,24,14,55,25],[16,45,15,14,46,16],[6,147,117,4,148,118],[6,73,45,14,74,46],[11,54,24,16,55,25],[30,46,16,2,47,17],[8,132,106,4,133,107],[8,75,47,13,76,48],[7,54,24,22,55,25],[22,45,15,13,46,16],[10,142,114,2,143,115],[19,74,46,4,75,47],[28,50,22,6,51,23],[33,46,16,4,47,17],[8,152,122,4,153,123],[22,73,45,3,74,46],[8,53,23,26,54,24],[12,45,15,28,46,16],[3,147,117,10,148,118],[3,73,45,23,74,46],[4,54,24,31,55,25],[11,45,15,31,46,16],[7,146,116,7,147,117],[21,73,45,7,74,46],[1,53,23,37,54,24],[19,45,15,26,46,16],[5,145,115,10,146,116],[19,75,47,10,76,48],[15,54,24,25,55,25],[23,45,15,25,46,16],[13,145,115,3,146,116],[2,74,46,29,75,47],[42,54,24,1,55,25],[23,45,15,28,46,16],[17,145,115],[10,74,46,23,75,47],[10,54,24,35,55,25],[19,45,15,35,46,16],[17,145,115,1,146,116],[14,74,46,21,75,47],[29,54,24,19,55,25],[11,45,15,46,46,16],[13,145,115,6,146,116],[14,74,46,23,75,47],[44,54,24,7,55,25],[59,46,16,1,47,17],[12,151,121,7,152,122],[12,75,47,26,76,48],[39,54,24,14,55,25],[22,45,15,41,46,16],[6,151,121,14,152,122],[6,75,47,34,76,48],[46,54,24,10,55,25],[2,45,15,64,46,16],[17,152,122,4,153,123],[29,74,46,14,75,47],[49,54,24,10,55,25],[24,45,15,46,46,16],[4,152,122,18,153,123],[13,74,46,32,75,47],[48,54,24,14,55,25],[42,45,15,32,46,16],[20,147,117,4,148,118],[40,75,47,7,76,48],[43,54,24,22,55,25],[10,45,15,67,46,16],[19,148,118,6,149,119],[18,75,47,31,76,48],[34,54,24,34,55,25],[20,45,15,61,46,16]],j.getRSBlocks=function(a,b){var c=j.getRsBlockTable(a,b);if(void 0==c)throw new Error("bad rs block @ typeNumber:"+a+"/errorCorrectLevel:"+b);for(var d=c.length/3,e=[],f=0;d>f;f++)for(var g=c[3*f+0],h=c[3*f+1],i=c[3*f+2],k=0;g>k;k++)e.push(new j(h,i));return e},j.getRsBlockTable=function(a,b){switch(b){case d.L:return j.RS_BLOCK_TABLE[4*(a-1)+0];case d.M:return j.RS_BLOCK_TABLE[4*(a-1)+1];case d.Q:return j.RS_BLOCK_TABLE[4*(a-1)+2];case d.H:return j.RS_BLOCK_TABLE[4*(a-1)+3];default:return void 0}},k.prototype={get:function(a){var b=Math.floor(a/8);return 1==(1&this.buffer[b]>>>7-a%8)},put:function(a,b){for(var c=0;b>c;c++)this.putBit(1==(1&a>>>b-c-1))},getLengthInBits:function(){return this.length},putBit:function(a){var b=Math.floor(this.length/8);this.buffer.length<=b&&this.buffer.push(0),a&&(this.buffer[b]|=128>>>this.length%8),this.length++}};var l=[[17,14,11,7],[32,26,20,14],[53,42,32,24],[78,62,46,34],[106,84,60,44],[134,106,74,58],[154,122,86,64],[192,152,108,84],[230,180,130,98],[271,213,151,119],[321,251,177,137],[367,287,203,155],[425,331,241,177],[458,362,258,194],[520,412,292,220],[586,450,322,250],[644,504,364,280],[718,560,394,310],[792,624,442,338],[858,666,482,382],[929,711,509,403],[1003,779,565,439],[1091,857,611,461],[1171,911,661,511],[1273,997,715,535],[1367,1059,751,593],[1465,1125,805,625],[1528,1190,868,658],[1628,1264,908,698],[1732,1370,982,742],[1840,1452,1030,790],[1952,1538,1112,842],[2068,1628,1168,898],[2188,1722,1228,958],[2303,1809,1283,983],[2431,1911,1351,1051],[2563,1989,1423,1093],[2699,2099,1499,1139],[2809,2213,1579,1219],[2953,2331,1663,1273]],o=function(){var a=function(a,b){this._el=a,this._htOption=b};return a.prototype.draw=function(a){function g(a,b){var c=document.createElementNS("http://www.w3.org/2000/svg",a);for(var d in b)b.hasOwnProperty(d)&&c.setAttribute(d,b[d]);return c}var b=this._htOption,c=this._el,d=a.getModuleCount();Math.floor(b.width/d),Math.floor(b.height/d),this.clear();var h=g("svg",{viewBox:"0 0 "+String(d)+" "+String(d),width:"100%",height:"100%",fill:b.colorLight});h.setAttributeNS("http://www.w3.org/2000/xmlns/","xmlns:xlink","http://www.w3.org/1999/xlink"),c.appendChild(h),h.appendChild(g("rect",{fill:b.colorDark,width:"1",height:"1",id:"template"}));for(var i=0;d>i;i++)for(var j=0;d>j;j++)if(a.isDark(i,j)){var k=g("use",{x:String(i),y:String(j)});k.setAttributeNS("http://www.w3.org/1999/xlink","href","#template"),h.appendChild(k)}},a.prototype.clear=function(){for(;this._el.hasChildNodes();)this._el.removeChild(this._el.lastChild)},a}(),p="svg"===document.documentElement.tagName.toLowerCase(),q=p?o:m()?function(){function a(){this._elImage.src=this._elCanvas.toDataURL("image/png"),this._elImage.style.display="block",this._elCanvas.style.display="none"}function d(a,b){var c=this;if(c._fFail=b,c._fSuccess=a,null===c._bSupportDataURI){var d=document.createElement("img"),e=function(){c._bSupportDataURI=!1,c._fFail&&_fFail.call(c)},f=function(){c._bSupportDataURI=!0,c._fSuccess&&c._fSuccess.call(c)};return d.onabort=e,d.onerror=e,d.onload=f,d.src="data:image/gif;base64,iVBORw0KGgoAAAANSUhEUgAAAAUAAAAFCAYAAACNbyblAAAAHElEQVQI12P4//8/w38GIAXDIBKE0DHxgljNBAAO9TXL0Y4OHwAAAABJRU5ErkJggg==",void 0}c._bSupportDataURI===!0&&c._fSuccess?c._fSuccess.call(c):c._bSupportDataURI===!1&&c._fFail&&c._fFail.call(c)}if(this._android&&this._android<=2.1){var b=1/window.devicePixelRatio,c=CanvasRenderingContext2D.prototype.drawImage;CanvasRenderingContext2D.prototype.drawImage=function(a,d,e,f,g,h,i,j){if("nodeName"in a&&/img/i.test(a.nodeName))for(var l=arguments.length-1;l>=1;l--)arguments[l]=arguments[l]*b;else"undefined"==typeof j&&(arguments[1]*=b,arguments[2]*=b,arguments[3]*=b,arguments[4]*=b);c.apply(this,arguments)}}var e=function(a,b){this._bIsPainted=!1,this._android=n(),this._htOption=b,this._elCanvas=document.createElement("canvas"),this._elCanvas.width=b.width,this._elCanvas.height=b.height,a.appendChild(this._elCanvas),this._el=a,this._oContext=this._elCanvas.getContext("2d"),this._bIsPainted=!1,this._elImage=document.createElement("img"),this._elImage.style.display="none",this._el.appendChild(this._elImage),this._bSupportDataURI=null};return e.prototype.draw=function(a){var b=this._elImage,c=this._oContext,d=this._htOption,e=a.getModuleCount(),f=d.width/e,g=d.height/e,h=Math.round(f),i=Math.round(g);b.style.display="none",this.clear();for(var j=0;e>j;j++)for(var k=0;e>k;k++){var l=a.isDark(j,k),m=k*f,n=j*g;c.strokeStyle=l?d.colorDark:d.colorLight,c.lineWidth=1,c.fillStyle=l?d.colorDark:d.colorLight,c.fillRect(m,n,f,g),c.strokeRect(Math.floor(m)+.5,Math.floor(n)+.5,h,i),c.strokeRect(Math.ceil(m)-.5,Math.ceil(n)-.5,h,i)}this._bIsPainted=!0},e.prototype.makeImage=function(){this._bIsPainted&&d.call(this,a)},e.prototype.isPainted=function(){return this._bIsPainted},e.prototype.clear=function(){this._oContext.clearRect(0,0,this._elCanvas.width,this._elCanvas.height),this._bIsPainted=!1},e.prototype.round=function(a){return a?Math.floor(1e3*a)/1e3:a},e}():function(){var a=function(a,b){this._el=a,this._htOption=b};return a.prototype.draw=function(a){for(var b=this._htOption,c=this._el,d=a.getModuleCount(),e=Math.floor(b.width/d),f=Math.floor(b.height/d),g=['<table style="border:0;border-collapse:collapse;">'],h=0;d>h;h++){g.push("<tr>");for(var i=0;d>i;i++)g.push('<td style="border:0;border-collapse:collapse;padding:0;margin:0;width:'+e+"px;height:"+f+"px;background-color:"+(a.isDark(h,i)?b.colorDark:b.colorLight)+';"></td>');g.push("</tr>")}g.push("</table>"),c.innerHTML=g.join("");var j=c.childNodes[0],k=(b.width-j.offsetWidth)/2,l=(b.height-j.offsetHeight)/2;k>0&&l>0&&(j.style.margin=l+"px "+k+"px")},a.prototype.clear=function(){this._el.innerHTML=""},a}();QRCode=function(a,b){if(this._htOption={width:256,height:256,typeNumber:4,colorDark:"#000000",colorLight:"#ffffff",correctLevel:d.H},"string"==typeof b&&(b={text:b}),b)for(var c in b)this._htOption[c]=b[c];"string"==typeof a&&(a=document.getElementById(a)),this._android=n(),this._el=a,this._oQRCode=null,this._oDrawing=new q(this._el,this._htOption),this._htOption.text&&this.makeCode(this._htOption.text)},QRCode.prototype.makeCode=function(a){this._oQRCode=new b(r(a,this._htOption.correctLevel),this._htOption.correctLevel),this._oQRCode.addData(a),this._oQRCode.make(),this._el.title=a,this._oDrawing.draw(this._oQRCode),this.makeImage()},QRCode.prototype.makeImage=function(){"function"==typeof this._oDrawing.makeImage&&(!this._android||this._android>=3)&&this._oDrawing.makeImage()},QRCode.prototype.clear=function(){this._oDrawing.clear()},QRCode.CorrectLevel=d}();


// 视图：发现 / 榜单 / 搜索 / 本地 / 聚合 / 音源（洛雪式布局）
// 数据层不变：云音乐（freesound 经本地代理）、本地列表、聚合、可插拔音源
var state = {
  view:'discover', dsort:'def',   // 2026-11-14：默认走随机推荐歌单，不用固定热度榜
  area:'',                       // 2026-11-30：歌单广场地区筛选，空=不筛选
  artist:'',                     // 12-03：地区分类下选中的歌手，空=显示歌手列表
  chartTag:null, chartTitle:'热门音乐', chartLoaded:{},
  // 12-03：发现页风格/情绪标签点进来时，强制走关键词取数（sound/search），
  // 不再被 lx 真实榜单分支接管——否则标题写「史诗」内容却是默认官方榜。
  tagMode:false,
  // build234：落雪式真实榜单。chartBoard = 当前选中的榜；chartGroups = 分组定义。
  // chartTag/chartTitle/chartLoaded 留给 tags 回退模式，别混用。
  chartBoard:null, chartGroups:null, chartPage:1, chartTotal:0,
  page:1, num:20, end:false,
  cur:null, curEl:null, pmode:'list', pvRetry:0, playSeq:0,
  // 播放队列作用域：点播那一刻所在列表的行快照。切视图/点开别的歌单都不改队列，
  // 只有再次点播才重新锁定（落雪式「你点哪首，队列就是那个列表」）。
  // build323：快照行即使脱离 DOM 也留在队列里；另外记住队列身份/位置，
  // 换源只改播放链接，绝不改队列身份，播完按队列顺序接着下一首。
  queueRows:null, queueIds:null, queuePos:-1, queueCurId:null,
  // 2026-11-26：点播时连同「从哪个歌单/榜单点的」一起记下来，
  // 播放条「回来源」据此一键跳回原列表；只记来源，不改播放队列。
  playSrc:null,
  // 落雪式搜索：当前音源（'all'=聚合，或 wy/kw/kg…）、当前类型（song/songlist）
  gsrc:'all', gtype:'song', gsrcReady:false,
  // 三栏 + 皮肤：由 /api/ui/config 填，默认三栏开、皮肤跟随开
  ui:{ three_col:true, skin_follow:true, skin_mode:'wallpaper', skin_bg:'', skin_view_alpha:0.66 }
};
var $ = function(s){ return document.querySelector(s); };
var au = document.getElementById('au');

function post(path, params){
  var body = Object.keys(params).map(function(k){
    return encodeURIComponent(k)+'='+encodeURIComponent(params[k]);
  }).join('&');
  return fetch('/api/'+path, {
    method:'POST',
    headers:{'Content-Type':'application/x-www-form-urlencoded'},
    body:body
  }).then(function(r){
    // ★ 2026-11-09：代理转发失败会返回 502 JSON，旧代码只 r.json() 就当成功，
    // 于是「热门精选」把空 result 当成「暂无数据」、既不报错也不重试。
    // 这里把 HTTP 错误 / 业务错误码抛出去，交给 cloudPager 的退避重试。
    return r.json().then(function(j){
      if (!r.ok || (j && typeof j.code === 'number' && j.code >= 400))
        throw new Error((j && j.msg) || ('HTTP ' + r.status));
      return j;
    });
  });
}
function get(path){
  return fetch(path).then(function(r){ return r.json(); });
}

// ============ UI 配置：三栏 + 皮肤跟随（主窗口径，env 可覆盖）============
function hexToRgb(h){
  h = String(h || '').replace('#','');
  if (h.length === 3) h = h[0]+h[0]+h[1]+h[1]+h[2]+h[2];
  if (h.length !== 6) return null;
  var n = parseInt(h, 16);
  return isNaN(n) ? null : [(n>>16)&255,(n>>8)&255,n&255];
}
// 皮肤跟随（2026-11-24 重修）：
// 旧版只改 --bg 等变量，但侧栏/顶栏/播放条/卡片全是写死色，改了等于没改；
// 且默认 tint 取的是「向白提亮 60%」的近白色，跟主窗蓝色壁纸一点都不像。
// 现在颜色统一走变量，默认铺主窗当前壁纸，栏/卡片半透明让壁纸透出来。
function mixWhite(rgb, f){
  return 'rgb(' + rgb.map(function(v){
    return Math.round(v + (255 - v) * f);
  }).join(',') + ')';
}
function applySkin(bg, mode, ver, alpha){
  var rgb = hexToRgb(bg);
  if (!rgb) return;
  var root = document.documentElement;
  var rgba = function(a){ return 'rgba(' + rgb.join(',') + ',' + a + ')'; };
  // 内容区白底不透明度：后端下发，钳到 .30~.90。老后端没这个字段时默认
  // .66 —— 绝不能是 0/transparent，深色正文会糊在壁纸上（build229 真机）。
  var va = (typeof alpha === 'number' && isFinite(alpha))
         ? Math.max(0.30, Math.min(0.90, alpha)) : 0.66;
  if (mode === 'wallpaper'){
    // 铺真壁纸：栏是半透明皮肤主色、卡片半透明白，内容区留一层白底兜住正文。
    root.style.setProperty('--bg', bg);
    root.style.setProperty('--bg-top', mixWhite(rgb, .55));
    root.style.setProperty('--bg-soft', mixWhite(rgb, .45));
    root.style.setProperty('--bg-card', mixWhite(rgb, .82));
    root.style.setProperty('--wall-panel', rgba(.42));
    root.style.setProperty('--surface', 'rgba(255,255,255,.76)');
    root.style.setProperty('--view-bg', 'rgba(255,255,255,' + va + ')');
    root.style.setProperty('--line', rgba(.35));
    root.style.setProperty('--line-soft', rgba(.22));
    root.style.setProperty('--accent-soft', rgba(.28));
    root.style.setProperty('--hover', rgba(.30));
    document.body.classList.add('skin-wallpaper');
    // v 随皮肤/壁纸变化，避免换肤后浏览器拿缓存里的旧壁纸。
    document.body.style.backgroundImage =
      "url('/api/ui/wallpaper?v=" + encodeURIComponent(ver || '1') + "')";
  } else {
    // tint：不提亮到近白，栏要明显跟着主窗变色；卡片保持纯白保证可读。
    root.style.setProperty('--bg', mixWhite(rgb, .30));
    root.style.setProperty('--bg-top', mixWhite(rgb, .55));
    root.style.setProperty('--bg-soft', mixWhite(rgb, .48));
    root.style.setProperty('--bg-card', mixWhite(rgb, .88));
    root.style.setProperty('--wall-panel', mixWhite(rgb, .48));
    root.style.setProperty('--surface', '#ffffff');
    root.style.setProperty('--view-bg', 'rgba(255,255,255,.72)');
    root.style.setProperty('--line', mixWhite(rgb, .35));
    root.style.setProperty('--line-soft', mixWhite(rgb, .55));
    root.style.setProperty('--accent-soft', mixWhite(rgb, .62));
    root.style.setProperty('--hover', mixWhite(rgb, .42));
    document.body.classList.remove('skin-wallpaper');
    document.body.style.backgroundImage = '';
  }
}
function loadUiConfig(){
  return get('/api/ui/config').then(function(c){
    if (!c || !c.ok) return;
    state.ui = c;
    // 三栏：只在「我的」显示中间列；回两栏时彻底隐藏。
    syncMidbar();
    // 皮肤跟随：优先用未提亮的皮肤原始主色 skin_main，老后端回退 skin_bg。
    var main = c.skin_main || c.skin_bg;
    if (c.skin_follow && main){
      var mode = c.skin_mode;
      if (mode === 'wallpaper' && !c.has_wallpaper) mode = 'tint';
      applySkin(main, mode, c.wallpaper_v, c.skin_view_alpha);
    }
  }).catch(function(){});
}

// 中间歌单列是否显示：三栏开 + 当前在「我的」或「歌单详情」
function midbarVisible(v){
  return !!state.ui.three_col && (v === 'my' || v === 'playlist');
}
function syncMidbar(){
  var mb = document.getElementById('midbar');
  if (mb) mb.classList.toggle('hidden', !midbarVisible(state.view));
  if (midbarVisible(state.view)) renderMidbar();
}

// 取链（带自动换源兜底）：先用 plat/id 原样取；取不到才让后端用歌名/歌手/
// 专辑/时长做严格匹配找同款其它版本（绝不换 DJ/翻唱），验活后返回。
// row 传入时自动带上它的元数据；没有 row 就只用 plat/id。
function urlTrySwitch(plat, sid, row){
  var q = '/api/builtin/url_auto_switch?plat=' + encodeURIComponent(plat)
        + '&id=' + encodeURIComponent(sid);
  if (row){
    q += '&name=' + encodeURIComponent(row.dataset.cn || '')
       + '&singer=' + encodeURIComponent(row.dataset.cs || '')
       + '&album=' + encodeURIComponent(row.dataset.album || '')
       + '&interval=' + encodeURIComponent(row.dataset.dur || 0);
  }
  // 兼容回退：若真机 exe 尚未同步到带新接口的后端（404/解析失败），
  // 退回原样取链，保证不比旧版差——绝不让新页面把播放整条搞挂。
  return get(q).catch(function(){
    return get('/api/builtin/url?plat=' + encodeURIComponent(plat)
               + '&id=' + encodeURIComponent(sid));
  });
}
// 自动换源成功后，把「实际在播的同款版本」回写到行上，播放条显示真正在播的歌
function markSwitched(row, u){
  if (!row || !u || !u.auto_switched) return;
  row.dataset.sName = u.switched_name || '';
  row.dataset.sSinger = (u.switched_singer ? u.switched_singer + ' · ' : '')
      + srcLabel(u.switched_to || '') + '（同款版本）';
}
// 失败提示细分：区分「没有同款版本 / 同款版本也都失效 / 单纯取链失败」
function failMsg(u, fallback){
  if (!u) return fallback || '取不到直链';
  if (u.reason === 'no_match') return '没找到这首歌在其它音源的可靠同款，为避免换成 DJ / 翻唱版，宁可不播。';
  if (u.reason === 'all_dead') return '这首歌和同款其它版本都取不到可用链接（版权或音源失效）。';
  return u.err || fallback || '取不到直链';
}

function fmtTime(s){ s=Math.floor(+s||0); var m=Math.floor(s/60), q=s%60; return m+':'+(q<10?'0':'')+q; }

// 2026-11-22：界面不出现任何第三方平台名称/标识，统一用自家中性叫法。
// 底层平台 id（wy/kw/kg/fs）一个不动，只换显示文字。
var SRC_LABEL = {
  wy:'在线曲库', kw:'备选曲库', kg:'扩展曲库', tx:'综合曲库', fs:'音效素材',
  '聚合搜索':'全部曲库', '聚合搜索 · 备选':'备选曲库',
  '聚合搜索 · 扩展':'扩展曲库', '云音乐 · 音效素材':'音效素材',
  '网易云':'在线曲库', '酷我':'备选曲库', '酷狗':'扩展曲库', '云音乐':'音效素材'
};
function srcLabel(name){
  var s = String(name || '');
  return SRC_LABEL[s] || (SRC_LABEL[s.replace(/\s+/g,' ')] || s);
}
function fmtSize(b){ b=+b||0; return (b/1048576).toFixed(1)+' MB'; }
function esc(s){ return (s||'').replace(/[&<>"]/g, function(c){
  return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }

// ================= 视图切换 =================
var VIEW_TITLE = { discover:'发现', chart:'排行榜', search:'搜索',
                   local:'本地音乐', my:'我的', collect:'聚合音乐',
                   source:'音源管理' };
function setView(v){
  state.view = v;
  document.querySelectorAll('.nav').forEach(function(b){
    b.classList.toggle('on', b.dataset.v === v);
  });
  document.querySelectorAll('.vw').forEach(function(x){ x.classList.add('hidden'); });
  var box = document.getElementById('v_' + v);
  if (box) box.classList.remove('hidden');
  $('#vtitle').textContent = VIEW_TITLE[v] || '';
  syncMidbar();  // 三栏：只在「我的/歌单详情」显示中间列
  stopLxPoll();
  _lastOrderSig = '';        // 换视图：重新按当前排序摆一次
  if (v === 'discover') loadDiscover();
  else if (v === 'chart') loadChart();
  else if (v === 'local') loadLocal();
  else if (v === 'my') showMy();
  else if (v === 'collect') showCollect();
  else if (v === 'source'){ initSources(); }
  else if (v === 'playlist'){
    // 从发现页直接点进在线歌单详情时，本地歌单还没拉过；不在这里补一次，
    // 左侧「我的歌单」就会拿空 state.my.data 画出「还没有歌单」。
    loadMy();
    loadPlaylist();
  }
  else if (v === 'search'){ var g = $('#gq'); if (g) g.focus(); }
}
document.querySelectorAll('.nav').forEach(function(b){
  b.onclick = function(){
    // 点左侧「排行榜」= 回真实榜单，别残留上次风格标签的关键词取数
    if (b.dataset.v === 'chart') state.tagMode = false;
    setView(b.dataset.v);
  };
});
// 搜索结果 / 歌单详情是「第二屏」：头部右上统一回发现页，按钮不随标题刷新被冲掉
function setHeadHtml(head, html){
  var t = head && head.querySelector('.head-txt');
  if (t) t.innerHTML = html;
}
document.getElementById('search_back').onclick = function(){ setView('discover'); };
document.getElementById('pl_back').onclick = function(){
  // 落雪式：搜索页点开的歌单返回搜索，其余回发现页
  if (state.plFrom === 'search' && state.gq){
    $('#gq').value = state.gq;
    doGSearch();
  } else setView('discover');
};

// ================= 温馨提示 =================
function showTip(text, mode){
  var tip = document.getElementById('tip');
  document.getElementById('tiptext').textContent = text;
  // build324：用户反馈「提示也不是七彩跑马灯」——除显式 mode==='plain' 外，
  // 所有顶部提示（含取链失败、链接失效、已跳过）统一走七彩跑马灯。
  tip.classList.toggle('rainbow', mode !== 'plain');
  tip.classList.add('show');
  clearTimeout(showTip._t);
  showTip._t = setTimeout(hideTip, 6000);
}
function hideTip(){
  var tip = document.getElementById('tip');
  tip.classList.remove('show');
  tip.classList.remove('rainbow');
}
// 取链等待期常驻提示：不设自动隐藏定时器（6 秒那条会把等待提示抹掉），
// 由 bsPlay 结果阶段显式 hideTip() 收尾。
function showTipWait(text){
  var tip = document.getElementById('tip');
  document.getElementById('tiptext').textContent = text;
  // 2026-11-30 用户要求：等待提示与版权结果提示同样用七彩跑马灯
  tip.classList.add('rainbow');
  tip.classList.add('show');
  clearTimeout(showTip._t);
}
// 2026-11-09 用户反馈「点击下载无直连提示」：无直链的曲目以前渲染成 disabled
// 按钮，点了浏览器根本不派发 click，用户以为软件没反应。统一走这个入口：
// 有直链才下载，没有就给一条看得见的顶部提示，并且不再把按钮改成永久禁用。
function dlClick(row){
  if (!row || !row.dataset.dlu){
    showTip('这首没有下载直链（音源未提供可用地址，多为会员 / 版权受限），可先试听或换一首');
    return;
  }
  startDownload(row);
}

// ================= 通用：云音乐曲目行（表格感） =================
function trackRow(s, i){
  var name = s.title_zh || s.title || s.filename || '';
  var brand = (s.brand && s.brand.name) || s.brandkey || '';
  var d = document.createElement('div');
  d.className = 'row';
  d.dataset.id = s.soundid; d.dataset.pv = s.preview || '';
  if (state.cur && d.dataset.id === state.cur) d.classList.add('playing');
  d.dataset.dlu = s.preview || ''; d.dataset.dln = name;
  d.dataset.dlsrc = 'cloud';          // 云音乐下载额度与聚合音乐分开计
  d.dataset.cn = name; d.dataset.cs = brand;
  d.dataset.at = s.addtime || '';
  d.innerHTML =
    '<span class="idx">'+(i+1)+'</span>' +
    '<img src="'+esc(s.photo)+'" loading="lazy" onerror="this.outerHTML=&quot;<span class=ph>♪</span>&quot;">'+
    '<span class="meta"><div class="t">'+esc(name)+'</div>' +
    '<div class="s">'+fmtSize(s.size)+' · '+esc(s.addtime||'')+'</div></span>' +
    '<span class="col art">'+esc(brand)+'</span>' +
    '<span class="col dur">'+fmtTime(s.playtime)+'</span>' +
    '<span class="ops">' +
    '<button class="btn play">播放</button>' +
    (s.preview ? '<button class="btn dl">下载</button>'
               : '<button class="btn dl nolink" title="点击了解为什么无法下载">无直链</button>') +
    '<button class="btn fav" title="加入聚合音乐">收藏</button></span>';
  d.querySelector('.play').onclick = function(){ playRow(d); };
  d.querySelector('.dl').onclick = function(){ dlClick(d); };
  d.querySelector('.fav').onclick = function(){ addToCollect(d); };
  return d;
}
// 热门精选用的封面卡片（区别于 trackRow 的表格行）。整卡点击播放，
// 操作按钮点停冒泡，避免误触整卡播放。
function hotCard(s, i){
  var name = s.title_zh || s.title || s.filename || '';
  var brand = (s.brand && s.brand.name) || s.brandkey || '';
  var d = document.createElement('div');
  d.className = 'hcard';
  d.dataset.id = s.soundid; d.dataset.pv = s.preview || '';
  if (state.cur && d.dataset.id === state.cur) d.classList.add('playing');
  d.dataset.dlu = s.preview || ''; d.dataset.dln = name;
  d.dataset.dlsrc = 'cloud';          // 云音乐下载额度与聚合音乐分开计
  d.dataset.cn = name; d.dataset.cs = brand;
  d.dataset.at = s.addtime || '';
  d.innerHTML =
    '<img class="cov" src="'+esc(s.photo)+'" loading="lazy" '
    + 'onerror="this.outerHTML=&quot;<div class=&quot;cov ph&quot;>♪</div>&quot;">'
    + '<div class="info">'
    +   '<div class="t">'+esc(name)+'</div>'
    +   '<div class="s">'+esc(brand)+' · '+fmtTime(s.playtime)+'</div>'
    +   '<div class="ops">'
    +     '<button class="btn play">播放</button>'
    +     (s.preview ? '<button class="btn dl">下载</button>'
                   : '<button class="btn dl nolink" title="点击了解为什么无法下载">无直链</button>')
    +     '<button class="btn fav">收藏</button>'
    +   '</div>'
    + '</div>';
  d.onclick = function(e){ if (e.target.closest('.ops')) return; playRow(d); };
  d.querySelector('.play').onclick = function(e){ e.stopPropagation(); playRow(d); };
  d.querySelector('.dl').onclick = function(e){ e.stopPropagation(); dlClick(d); };
  d.querySelector('.fav').onclick = function(e){ e.stopPropagation(); addToCollect(d); };
  return d;
}
// 服务端每页条数是**固定**的：sound/search 恒为 12（传 num 无效），
// sound/data/hot 认 num=20。分页 page 从 1 开始，越界返回空数组。
var SEARCH_NUM = 12, HOT_NUM = 20;
var MIN_GAP = 800;      // 两次云端请求的最小间隔（毫秒），防上游按 IP 限流
function fetchCloud(tag, page){
  if (tag){
    return post('sound/search', { keyword: tag, num: SEARCH_NUM, page: page })
      .then(function(j){
        var r = (j && j.result) || {};
        return { list: r.sound || [], total: r.total || 0, per: SEARCH_NUM };
      });
  }
  return post('sound/data/hot', { num: HOT_NUM, page: page }).then(function(j){
    var r = (j && j.result) || [];
    return { list: r, total: 0, per: HOT_NUM };
  });
}

// 云列表分页器：先拉第 1 页，点「加载更多」逐页追加。
// · 按 soundid 去重（跨页偶有重复条目）
// · 本页不足一页 / 已到 total / 无新条目 → 结束
// · 结束且有 total 时补一行「共 N 首」
function cloudPager(box, tag, emptyHtml, onAppend, rowFn){
  // 代次：同一个 box 被新分类接管后，旧 pager 的迟到响应必须丢弃，
  // 否则快速切分类时会把上一个榜单的曲目追加到新列表里。
  var gen = (box.__gen = (box.__gen || 0) + 1);
  var st = { page:1, total:0, per:(tag ? SEARCH_NUM : HOT_NUM),
             seen:{}, idx:0, end:false, busy:false, retried:false,
             lastAt:0, timer:null };
  var pager = { end:false, more:function(){ load(); }, st:st };

  function key(s){
    return String(s.soundid || s.id || '') || ((s.title || '') + '|' + (s.size || ''));
  }
  function finish(){
    st.end = true; pager.end = true;
    st.busy = false;
  }
  function load(){
    if (st.busy || st.end) return;
    if (!document.body.contains(box)) return;
    // 上游按 IP 限流：短时间连续请求会被直接断连（实测连翻几十页即触发，
    // 之后整个客户端都拿不到数据）。所以两次请求之间强制留出间隔。
    var wait = MIN_GAP - (Date.now() - (st.lastAt || 0));
    if (wait > 0){
      if (st.timer) clearTimeout(st.timer);
      st.timer = setTimeout(load, wait);
      return;
    }
    st.timer = null;
    st.busy = true;
    st.lastAt = Date.now();
    var isFirst = (st.page === 1);
    var b0 = box.querySelector('button.more');
    if (b0){ b0.textContent = '正在加载…'; b0.disabled = true; }

    fetchCloud(tag, st.page).then(function(res){
      if (box.__gen !== gen || !document.body.contains(box)) return;
      var list = res.list || [];
      st.per = res.per || st.per;
      if (res.total) st.total = res.total;

      if (isFirst && !list.length){
        box.innerHTML = emptyHtml || '<div class="msg">暂无数据</div>';
        finish(); return;
      }
      var fresh = [];
      list.forEach(function(s){
        var k = key(s);
        if (!st.seen[k]){ st.seen[k] = 1; fresh.push(s); }
      });

      if (isFirst) box.innerHTML = '';
      var old = box.querySelector('button.more'); if (old) old.remove();
      fresh.forEach(function(s, i){ box.appendChild((rowFn||trackRow)(s, st.idx + i)); });
      st.idx += fresh.length;
      st.page += 1;
      st.retry = 0;
      if (onAppend){ try { onAppend(); } catch(e){} }

      var done = (st.total && st.idx >= st.total) || list.length < st.per || !fresh.length;
      st.busy = false;
      if (done){
        finish();
        if (st.total){
          var tip = document.createElement('div');
          tip.className = 'msg';
          tip.style.padding = '12px 16px';
          tip.style.textAlign = 'center';
          tip.textContent = '已全部加载 · 共 ' + st.idx + ' 首';
          box.appendChild(tip);
        }
        return;
      }
      pager.end = false;
      var b = document.createElement('button');
      b.className = 'more';
      b.textContent = '加载更多' + (st.total ? '（已 ' + st.idx + ' / ' + st.total + '）' : '');
      b.onclick = pager.more;
      box.appendChild(b);
    }).catch(function(){
      if (box.__gen !== gen) return;
      st.busy = false;
      // 上游对短时间连续请求会断连：退避重试 3 次（0.9s / 2.5s / 5s）。
      // 退避期间按钮显示倒计时，避免用户狂点把限流窗口越拉越长。
      var BACKOFF = [900, 2500, 5000];
      if ((st.retry || 0) < BACKOFF.length){
        var d = BACKOFF[st.retry++];
        st.lastAt = Date.now() + d;          // 下次请求至少等 d 毫秒
        var bb = box.querySelector('button.more');
        if (bb){
          bb.disabled = true;
          bb.textContent = '网络繁忙，' + Math.ceil(d / 1000) + ' 秒后自动重试…';
        }
        setTimeout(load, d);
        return;
      }
      st.retry = 0;
      var b = box.querySelector('button.more');
      if (b){ b.textContent = '加载失败，点击重试'; b.disabled = false; b.onclick = pager.more; }
      else if (isFirst){
        // 2026-11-09：失败后留一个可点的重试按钮，不必重开软件才能恢复。
        box.innerHTML = '';
        var rb = document.createElement('button');
        rb.className = 'more';
        rb.textContent = '加载失败，点击重试';
        rb.onclick = pager.more;
        box.appendChild(rb);
      }
      else if (st.total){
        var tip = document.createElement('div');
        tip.className = 'msg';
        tip.style.padding = '12px 16px';
        tip.textContent = '后面还有 ' + Math.max(0, st.total - st.idx) + ' 首，网络恢复后重新进入本榜单可继续';
        box.appendChild(tip);
      }
    });
  }
  load();
  return pager;
}
function appendRows(box, list, startIdx, pager){
  list.forEach(function(s, i){ box.appendChild(trackRow(s, startIdx + i)); });
  var old = box.querySelector('button.more'); if (old) old.remove();
  if (pager && !pager.end){
    var b = document.createElement('button');
    b.className = 'more'; b.textContent = '加载更多';
    b.onclick = pager.more;
    box.appendChild(b);
  }
}

// ================= 发现页 =================
var _tagsCache = null;
function fetchTags(){
  if (_tagsCache) return Promise.resolve(_tagsCache);
  return fetch('/api/tags').then(function(r){ return r.json(); })
    .then(function(j){ _tagsCache = (j && j.result) || []; return _tagsCache; })
    .catch(function(){ _tagsCache = []; return _tagsCache; });
}
// 音源选择不放在首页：用户要求「导入音源时就确定用哪个」，主页不做选择。
// 唯一入口是侧栏「音源管理」页（圆点选一个 + 底部确定）。

function loadDiscover(){
  var v = document.getElementById('v_discover');
  // 每次切回发现页都重新拉一批随机歌单：页面骨架复用，但列表数据不缓存。
  if (v.dataset.built) { applyDsort(); loadAggPreview(); return; }
  v.dataset.built = 1;
  v.innerHTML =
    '<div id="sortbar"><span class="lbl">排序</span>'
    + '<button class="srt on" data-s="def">默认</button>'
    + '<button class="srt" data-s="new">最新</button>'
    + '<button class="srt" data-s="hot">最热</button>'
    + '<button class="srt" id="pl_refresh" title="换一批随机歌单">换一批</button>'
    // 2026-12-03：地区分类紧跟「换一批」，同款 srt 样式、同排（用户定稿）。
    + '<button class="srt" data-a="cn" title="国内歌单">国内</button>'
    + '<button class="srt" data-a="hk" title="港台歌单（粤语 / 闽南语）">港台</button>'
    + '<button class="srt" data-a="west" title="欧美歌单">欧美</button>'
    + '<button class="srt" data-a="jpkr" title="日韩歌单">日韩</button></div>'
    // build270：音乐标签从底部挪到「换一批」下一行，填掉原来的空白条；
    // 歌单列表之前只出现一次，不再在热门精选下面重复。
    + '<div class="tagsec"><div class="tagentry"><svg class="ti" viewBox="0 0 24 24">'
    +   '<rect x="4" y="10" width="3" height="10"/><rect x="10" y="4" width="3" height="16"/>'
    +   '<rect x="16" y="7" width="3" height="13"/></svg>音乐标签</div>'
    +   '<div id="d_grid"></div></div>'
    + '<div class="grp-t">歌单<span class="agg-sub">发现好音乐</span></div>'
    + '<div id="agg_list"><div class="msg compact">加载中…</div></div>'
    + '<div class="grp-t">热门精选</div>'
    + '<div class="rows-box hot-grid" id="d_rows"><div class="msg compact">加载中…</div></div>';
  // 2026-11-14：只给带 data-s 的按钮绑排序；「换一批」单独绑刷新，
  // 否则点它会把 state.dsort 写成 undefined，排序状态被破坏。
  v.querySelectorAll('.srt[data-s]').forEach(function(b){
    b.onclick = function(){
      state.dsort = b.dataset.s;
      v.querySelectorAll('.srt[data-s]').forEach(function(x){ x.classList.remove('on'); });
      b.classList.add('on');
      applyDsort();
      loadAggPreview();
    };
  });
  var rf = document.getElementById('pl_refresh');
  if (rf) rf.onclick = function(){ state.area = ''; state.artist = ''; loadAggPreview(); };
  v.querySelectorAll('.srt[data-a]').forEach(function(b){
    b.onclick = function(){
      // 再点一次同一个分类 = 取消筛选，回到默认歌单广场。
      state.area = (state.area === b.dataset.a) ? '' : b.dataset.a;
      state.artist = '';
      v.querySelectorAll('.srt[data-a]').forEach(function(x){
        x.classList.toggle('on', x.dataset.a === state.area);
      });
      // 换一批（随机推荐）与地区互斥：地区筛选时不显示「换一批高亮」。
      if (rf) rf.classList.toggle('on', !state.area);
      loadAggPreview();
    };
  });
  loadAggPreview();
  loadHotRows();
  fetchTags().then(function(tags){
    var grid = document.getElementById('d_grid');
    if (!grid) return;
    var items = tags.filter(function(t){ return t.group === 'style' || t.group === 'mood'; });
    if (!items.length) items = tags.slice();
    if (!items.length){
      grid.innerHTML = '<div class="msg compact">分类加载失败，可改用「排行榜」浏览</div>';
      return;
    }
    var h = '<div class="taggrid">';
    items.forEach(function(t){
      h += '<button class="tagbtn" data-kw="'+esc(t.keyword)+'" data-t="'+esc(t.title)+'">'
         + esc(t.title) + '</button>';
    });
    h += '</div>';
    grid.innerHTML = h;
    grid.querySelectorAll('.tagbtn').forEach(function(c){
      c.onclick = function(){
        state.chartTag = c.dataset.kw;
        state.chartTitle = c.dataset.t;
        state.tagMode = true;          // 关键词取数，别走官方榜
        setView('chart');              // loadChart 内按 tagMode 渲染侧栏 + 取数
      };
    });
  });
}

// ===== 12-03 地区分类：歌手/专辑维度（不改 UI，只换内容）=====
// 每个地区配一组「搜索词」，不是歌手名单；真实歌手从搜索结果的 singer 字段聚合。
var AREA_KW = {
  cn:   ['华语经典', '经典老歌'],
  hk:   ['港台经典', '粤语经典'],
  west: ['欧美经典'],
  jpkr: ['日韩经典']
};
function _areaSearch(kw){
  return Promise.all(kw.map(function(k){
    return get('/api/builtin/search?q=' + encodeURIComponent(k)
      + '&limit=60&plats=wy&_=' + Date.now());
  }));
}
function _splitSingers(str){
  return String(str || '').split(/[\/、,，;；&]/).map(function(x){ return x.trim(); })
    .filter(function(x){ return x && !/^(V\.?A\.?|群星|Various|未知|unknown)$/i.test(x); });
}
function renderAreaArtists(box){
  if (state.artist){ renderArtistAlbums(box, state.artist); return; }
  // 代次：快速连点不同地区时，慢的那次响应必须丢弃，别覆盖新地区。
  var gen = (box.__areaGen = (box.__areaGen || 0) + 1);
  var area = state.area;
  var kws = AREA_KW[area] || [];
  box.className = 'pl-grid';
  box.innerHTML = '<div class="msg compact">歌手加载中…</div>';
  _areaSearch(kws).then(function(results){
    if (box.__areaGen !== gen || state.area !== area || state.artist) return;
    var rows = [];
    results.forEach(function(j){
      ((j && j.groups) || []).forEach(function(g){ rows = rows.concat(g.list || []); });
    });
    var agg = {};
    rows.forEach(function(song){
      _splitSingers(song.singer).forEach(function(n){
        if (!agg[n]) agg[n] = {name:n, n:0, pic:'', album:''};
        agg[n].n++;
        if (!agg[n].pic && song.pic) agg[n].pic = song.pic;
        if (!agg[n].album && song.album) agg[n].album = song.album;
      });
    });
    var names = Object.keys(agg).sort(function(a,b){ return agg[b].n - agg[a].n; });
    if (!names.length){ box.innerHTML = '<div class="msg compact">该地区暂无歌手，稍后重试。</div>'; return; }
    // 底部「加载更多」：数据已全在内存，分批显示，不动 UI/CSS、不加接口。
    var PAGE = 24, shown = 0;
    function drawBatch(){
      var old = document.getElementById('ar_more');
      if (old) old.parentNode.removeChild(old);
      var next = names.slice(shown, shown + PAGE);
      var tmp = document.createElement('div');
      var h = '';
      next.forEach(function(n){
        var o = agg[n];
        var cover = o.pic
          ? '<img src="'+esc(o.pic)+'" loading="lazy" onerror="this.outerHTML=&quot;<div class=&quot;pl-ph&quot;>♪</div>&quot;">'
          : '<div class="pl-ph">♪</div>';
        h += '<div class="pl-card" data-ar="'+esc(n)+'">'
          + '<div class="pl-cover">'+cover+'</div>'
          + '<div class="pl-name">'+esc(n)+'</div>'
          + '<div class="pl-by">歌手 · '+esc(o.album)+'</div>'
          + '<div class="pl-stat"><span>♪ '+o.n+' 首</span></div>'
          + '</div>';
      });
      tmp.innerHTML = h;
      while (tmp.firstChild) box.appendChild(tmp.firstChild);
      shown += next.length;
      box.querySelectorAll('.pl-card[data-ar]').forEach(function(c){
        c.onclick = function(){ state.artist = c.dataset.ar; renderAreaArtists(box); };
      });
      if (shown < names.length){
        var more = document.createElement('div');
        more.className = 'pl-card';
        more.id = 'ar_more';
        more.innerHTML = '<div class="pl-cover"><div class="pl-ph">↓</div></div>'
          + '<div class="pl-name">加载更多</div>'
          + '<div class="pl-by">还有 '+(names.length - shown)+' 位歌手</div>'
          + '<div class="pl-stat"><span>点此展开</span></div>';
        more.onclick = drawBatch;
        box.appendChild(more);
      }
    }
    box.innerHTML = '';
    drawBatch();
  }).catch(function(){
    if (box.__areaGen !== gen || state.area !== area || state.artist) return;
    box.innerHTML = '<div class="msg compact">歌手加载失败，检查网络后重试。</div>';
  });
}
function renderArtistAlbums(box, artist){
  var gen = (box.__areaGen = (box.__areaGen || 0) + 1);
  box.className = '';
  box.innerHTML = '<div class="msg compact">歌曲加载中…</div>';
  get('/api/builtin/search?q=' + encodeURIComponent(artist)
    + '&limit=60&plats=wy&_=' + Date.now()).then(function(j){
    if (box.__areaGen !== gen || state.artist !== artist) return;
    var raw = [];
    ((j && j.groups) || []).forEach(function(g){ raw = raw.concat(g.list || []); });
    var rows = raw.filter(function(s){
      return _splitSingers(s.singer).indexOf(artist) >= 0;
    });
    if (!rows.length){
      box.innerHTML = '<div class="msg compact">没找到 «'+esc(artist)+'» 的歌曲</div>';
      return;
    }
    // 按专辑分组（歌手 + 专辑 双层）
    var byAlbum = {};
    rows.forEach(function(s){
      var al = s.album || '单曲/未知专辑';
      // 精选/合集类合并，避免几十个专辑头把页面拉碎（只改内容，不动 UI）
      if (/精选|合集|纪念|Anniversary|Gold|超极品|Ultimate|Greatest|Best of/i.test(al)
          || al.indexOf('单曲') >= 0) al = '精选与单曲';
      (byAlbum[al] = byAlbum[al] || []).push(s);
    });
    var frag = document.createElement('div');
    Object.keys(byAlbum).forEach(function(al){
      var list = byAlbum[al].map(function(s,i){ return bsRow(s, i, true); }).filter(Boolean);
      if (!list.length) return;
      var wrap = document.createElement('div');
      wrap.className = 'grp';
      wrap.innerHTML = '<div class="grp-h"><i></i>'+esc(al)+' <small>'+list.length+' 首</small></div>';
      list.forEach(function(r){ wrap.appendChild(r); });
      frag.appendChild(wrap);
    });
    if (!frag.childNodes.length){
      box.innerHTML = '<div class="msg compact">«'+esc(artist)+'» 的歌曲暂不可播</div>';
      return;
    }
    var head = document.createElement('div');
    head.className = 'grp';
    head.innerHTML = '<div class="grp-h"><i></i>'+esc(artist)
      + ' <small>'+rows.length+' 首 · '+Object.keys(byAlbum).length+' 张专辑</small>'
      + '<button class="srt" id="ar_back" style="float:right">← 返回歌手</button></div>';
    box.innerHTML = '';
    box.appendChild(head);
    box.appendChild(frag);
    var back = document.getElementById('ar_back');
    if (back) back.onclick = function(){ state.artist = ''; renderAreaArtists(box); };
  }).catch(function(){
    if (box.__areaGen !== gen || state.artist !== artist) return;
    box.innerHTML = '<div class="msg compact">歌曲加载失败，检查网络后重试。</div>';
  });
}

function loadAggPreview(){
  // 发现页「歌单」区块：调取音源（洛雪式）的歌单列表，渲染成三列歌单卡片网格
  var box = document.getElementById('agg_list');
  if (!box) return;
  // 12-03：地区分类 = 歌手/专辑维度（UI 不动，复用现有 pl-card / bsRow / grp）。
  // 歌手名单从真实搜索结果聚合，不写死；取歌全走 exe 现成 /api/builtin/search。
  if (state.area){ renderAreaArtists(box); return; }
  box.className = 'pl-grid';
  box.innerHTML = '<div class="msg compact">加载中…</div>';
  var sort = state.dsort === 'new' ? 'new'
           : state.dsort === 'def' ? 'default' : 'hot';
  // 2026-11-14：带一次性时间戳，绕开 QWebEngine / 本地代理的 GET 缓存，
  // 保证「换一批」和每次切回发现页都真的重新随机，不拿到上一次的列表。
  var areaQ = state.area ? '&area=' + encodeURIComponent(state.area) : '';
  // build323：分类歌单从「每类 30 条精品池」提到 60 条全量池，
  // 港台同时取粤语 + 闽南语，避免只有十几首就没得翻。
  get('/api/builtin/playlists?sort=' + sort + '&limit=60' + areaQ + '&_=' + Date.now()).then(function(j){
    var box2 = document.getElementById('agg_list');
    if (!box2) return;
    var list = (j && j.list) || [];
    if (!list.length){
      box2.innerHTML = '<div class="msg compact">歌单暂时为空，稍后重试，'
        + '或点上方「音乐标签」浏览分类。</div>';
      return;
    }
    var h = '';
    list.forEach(function(p){
      h += '<div class="pl-card" data-pid="'+esc(p.id)+'" data-nm="'+esc(p.name)+'">'
        + '<div class="pl-cover"><img src="'+esc(p.cover)+'" loading="lazy"'
        +   ' onerror="this.outerHTML=&quot;<div class=&quot;pl-ph&quot;>♪</div>&quot;"></div>'
        + '<div class="pl-name">'+esc(p.name)+'</div>'
        + '<div class="pl-by">'+esc(p.creator || '未知')+'</div>'
        + '<div class="pl-stat"><span>♪ '+fmtCount(p.trackCount)+'</span>'
        +   '<span>🎧 '+fmtCount(p.playCount)+'</span></div>'
        + '</div>';
    });
    box2.innerHTML = h;
    box2.querySelectorAll('.pl-card').forEach(function(c){
      c.onclick = function(){ openPlaylist(c.dataset.pid, c.dataset.nm); };
    });
  }).catch(function(){
    var b = document.getElementById('agg_list');
    if (b) b.innerHTML = '<div class="msg compact">歌单加载失败，请检查网络后重试。</div>';
  });
}
function fmtCount(n){
  n = +n || 0;
  if (n >= 100000000) return (n / 100000000).toFixed(1).replace(/\.0$/, '') + '亿';
  if (n >= 10000) return (n / 10000).toFixed(1).replace(/\.0$/, '') + '万';
  return '' + n;
}
function openPlaylist(pid, name){
  state.playlistId = pid;
  state.playlistName = name || '歌单';
  state.plFrom = state.view;   // 落雪式：从搜索歌单点进来的，返回时回搜索
  setView('playlist');
}
function loadPlaylist(){
  var head = document.getElementById('pl_head');
  if (head) setHeadHtml(head, '歌单 · ' + esc(state.playlistName || ''));
  var box = document.getElementById('pl_rows');
  if (!box) return;
  if (box.dataset.built && box.dataset.pid === state.playlistId) return;
  box.dataset.pid = state.playlistId;
  box.dataset.built = 1;
  box.innerHTML = '<div class="msg">加载中…</div>';
  get('/api/builtin/songs?pid=' + encodeURIComponent(state.playlistId) + '&limit=200')
    .then(function(j){
      var list = (j && j.list) || [];
      var b = document.getElementById('pl_rows');
      if (!b) return;
      if (!list.length){ b.innerHTML = '<div class="msg">该歌单暂无歌曲</div>'; b.dataset.built = 0; return; }
      b.innerHTML = '';
      var n = 0;
      list.forEach(function(s){
        var row = bsRow(s, n, true);      // build188：翻唱/播不出的返回 null，跳过
        if (row){ b.appendChild(row); n++; }
      });
      if (!n){ b.innerHTML = '<div class="msg">这个歌单里的歌都是翻唱/播不出来的版本，已全部过滤。</div>'; b.dataset.built = 0; }
    })
    .catch(function(){
      var b = document.getElementById('pl_rows');
      if (b){ b.innerHTML = '<div class="msg">歌单歌曲加载失败，请检查网络后重试</div>'; b.dataset.built = 0; }
    });
}
function loadHotRows(){
  var box = document.getElementById('d_rows');
  if (!box) return;
  box.className = 'hot-grid';
  box.innerHTML = '<div class="msg compact">加载中…</div>';
  cloudPager(box, null, '<div class="msg compact">暂无数据，检查网络后重试</div>', applyDsort, hotCard);
}
function sortCloud(list){
  if (state.dsort === 'new'){
    return list.slice().sort(function(a, b){
      return String(b.addtime||'').localeCompare(String(a.addtime||''));
    });
  }
  return list;   // hot 接口本身就是热度序；「默认」同序
}
function applyDsort(){
  var box = document.getElementById('d_rows');
  if (!box) return;
  var rows = box.querySelectorAll('.row, .hcard');
  if (!rows.length) return;
  var arr = Array.prototype.map.call(rows, function(r){
    return { addtime: r.dataset.at || '', el: r };
  });
  if (state.dsort !== 'new'){ return; }
  arr.sort(function(a, b){ return b.addtime.localeCompare(a.addtime); });
  arr.forEach(function(x){ box.appendChild(x.el); });
  // 重排只搬 .row，分页按钮/结束提示要重新贴到末尾，否则会夹在列表中间
  var m = box.querySelector('button.more'); if (m) box.appendChild(m);
  Array.prototype.forEach.call(box.querySelectorAll('.msg'), function(t){
    if (t.parentNode === box) box.appendChild(t);
  });
}

// ================= 榜单页（build234：落雪式真实榜单） =================
// 两种口径由 /api/ui/config 的 chart_mode 一处下发，前端不写死：
//   lx   = 按曲库分组的真实榜单（飙升榜 / 热歌榜 / TOP500 / 地区榜…），
//          后端抓各平台官方榜单接口，歌曲与搜索结果同构，播放/下载/收藏全复用；
//   tags = 旧的「热门音乐 + 风格榜/情绪榜」免版权素材，YLAN_CHART_MODE=tags 回退。
var BOARD_PER = 30;
function chartMode(){
  return (state.ui && state.ui.chart_mode === 'tags') ? 'tags' : 'lx';
}
function loadChart(){
  var box = document.getElementById('chart_rows');
  // 切视图回来时同一个榜的 DOM 还在，别重复拉一遍；
  // 标签强制模式必须放行（标题/侧栏/内容都换成标签口径）。
  if (chartMode() === 'lx' && !state.tagMode && state.chartBoard && box
      && box.dataset.bid === state.chartBoard.bid && box.querySelector('.row')) return;
  if (state.tagMode && chartMode() === 'lx'){
    var sd = document.getElementById('chart_side');
    if (sd) renderChartSideTags(sd);   // 侧栏也换成风格/情绪标签，和内容对得上
  } else {
    renderChartSide();
  }
  if (chartMode() === 'tags' || state.tagMode) loadChartList();  // lx 榜单等 boards 回来再拉
}
// 旧口径原样保留：接口不通 / env 回退时自动落到这里，不让榜单页白屏。
function renderChartSideTags(side){
  var h = '<button class="citem'+(state.chartTag ? '' : ' on')
        + '" data-kw="" data-t="热门音乐">热门音乐</button>';
  side.innerHTML = h + '<div id="cside_more"></div>';
  side.querySelector('.citem').onclick = function(){ pickChart(this); };
  fetchTags().then(function(tags){
    var box = document.getElementById('cside_more');
    if (!box) return;
    var h2 = '';
    [['style','风格榜'], ['mood','情绪榜']].forEach(function(g){
      var items = (tags || []).filter(function(t){ return t.group === g[0]; });
      if (!items.length) return;
      h2 += '<div class="cgrp">'+g[1]+'</div>';
      items.forEach(function(t){
        h2 += '<button class="citem" data-kw="'+esc(t.keyword)+'" data-t="'
            + esc(t.title)+'">'+esc(t.title)+'</button>';
      });
    });
    if (!h2) h2 = '<div class="cgrp">分类加载失败</div>';
    box.innerHTML = h2;
    box.querySelectorAll('.citem').forEach(function(b){
      b.onclick = function(){ pickChart(b); };
    });
  });
}
function renderChartSide(){
  var side = document.getElementById('chart_side');
  if (!side) return;
  if (chartMode() === 'tags'){ renderChartSideTags(side); return; }
  side.innerHTML = '<div class="msg compact">榜单加载中…</div>';
  get('/api/chart/boards').then(function(j){
    var side2 = document.getElementById('chart_side');
    if (!side2) return;
    var groups = (j && j.groups) || [];
    if (!groups.length){ side2.innerHTML = '<div class="cgrp">榜单加载失败</div>'; return; }
    state.chartGroups = groups;
    var h = '';
    groups.forEach(function(g){
      var label = srcLabel(g.plat);
      if (label === g.plat) label = g.label || g.plat;  // srcLabel 未映射时用随包中性名
      h += '<div class="cgrp">'+esc(label)+'</div>';
      (g.boards || []).forEach(function(b){
        h += '<button class="citem" data-plat="'+esc(g.plat)+'" data-bid="'+esc(b.id)
          + '" data-t="'+esc(b.name)+'">'+esc(b.name)+'</button>';
      });
    });
    side2.innerHTML = h;
    side2.querySelectorAll('.citem').forEach(function(b){
      b.onclick = function(){ pickChart(b); };
    });
    var hit = null;
    if (state.chartBoard){
      side2.querySelectorAll('.citem').forEach(function(b){
        if (!hit && b.dataset.plat === state.chartBoard.plat
            && b.dataset.bid === state.chartBoard.bid) hit = b;
      });
    }
    if (!hit){
      hit = side2.querySelector('.citem');   // 落雪式：进页面默认第一组第一榜
      if (hit) state.chartBoard = {plat:hit.dataset.plat, bid:hit.dataset.bid,
                                   title:hit.dataset.t};
    }
    if (hit){ hit.classList.add('on'); loadChartList(); }
  }).catch(function(){
    // 后端还是旧版或接口不通 → 自动回退旧风格榜（不写死、不白屏）
    var side3 = document.getElementById('chart_side');
    if (!side3) return;
    if (state.ui) state.ui.chart_mode = 'tags';
    renderChartSideTags(side3);
    loadChartList();
  });
}
function pickChart(b){
  document.querySelectorAll('#chart_side .citem').forEach(function(x){ x.classList.remove('on'); });
  b.classList.add('on');
  // 标签侧栏项（有 data-kw）在 lx 模式下也必须继续走关键词取数，
  // 不能拿 undefined 的 plat/bid 去请求官方榜。
  if (b.dataset.kw !== undefined){
    state.tagMode = (chartMode() === 'lx');
    state.chartTag = b.dataset.kw || null;
    state.chartTitle = b.dataset.t || '热门音乐';
  } else {
    state.tagMode = false;
    if (chartMode() === 'lx'){
      state.chartBoard = {plat:b.dataset.plat, bid:b.dataset.bid, title:b.dataset.t};
    } else {
      state.chartTag = b.dataset.kw || null;
      state.chartTitle = b.dataset.t || '热门音乐';
    }
  }
  loadChartList();
}
function loadChartList(){
  var box = document.getElementById('chart_rows');
  if (!box) return;
  if (chartMode() !== 'lx' || state.tagMode){
    // 12-03：标签取数后必须清掉真榜 bid，否则点左侧「排行榜」回来时
    // loadChart 的早退条件（bid 相同 + 有 .row）会把标签歌留在真榜页串台。
    box.dataset.bid = '';
    $('#vtitle').textContent = '排行榜 · ' + state.chartTitle;
    box.innerHTML = '<div class="msg">加载中…</div>';
    // 之前只拉第 1 页就收工 → 史诗这类 400+ 首的榜单只显示 12 首。
    cloudPager(box, state.chartTag, '<div class="msg">该榜单暂时没有数据</div>');
    return;
  }
  if (!state.chartBoard) return;      // boards 还没回来，等 renderChartSide 调
  loadBoardPage(1);
}
function loadBoardPage(page){
  var box = document.getElementById('chart_rows');
  var bd = state.chartBoard;
  if (!box || !bd) return;
  // 代次机制与 cloudPager 同源：快速切榜时迟到的旧响应必须丢弃，防串台
  var gen = (box.__gen = (box.__gen || 0) + 1);
  state.chartPage = page;
  if (page === 1){
    box.dataset.bid = bd.bid;
    box.innerHTML = '<div class="msg">正在加载「'+esc(bd.title)+'」…</div>';
    $('#vtitle').textContent = '排行榜 · ' + esc(bd.title);
  }
  var loading = box.querySelector('button.more');
  if (loading){ loading.textContent = '正在加载…'; loading.disabled = true; }
  get('/api/chart/songs?plat=' + encodeURIComponent(bd.plat)
      + '&bid=' + encodeURIComponent(bd.bid)
      + '&page=' + page + '&limit=' + BOARD_PER)
  .then(function(j){
    if (box.__gen !== gen || !document.body.contains(box)) return;
    var list = (j && j.list) || [];
    var old = box.querySelector('button.more'); if (old) old.remove();
    if (page === 1){
      box.innerHTML = '';
      if (!list.length){
        box.innerHTML = '<div class="msg">'
          + ((j && j.ok === false) ? ('榜单暂时读不到：'+esc(j.err || ''))
                                   : '该榜单暂时没有数据') + '</div>';
        return;
      }
    }
    var n = box.querySelectorAll('.row').length;
    list.forEach(function(s){
      var row = bsRow(s, n, true, true);  // 榜单忠实展示官方排名，不过滤版本
      if (row){ box.appendChild(row); n++; }
    });
    // bsRow 过滤后序号要连号（同搜索页口径）；
    // 2026-11-29：榜单前 10 加火热 TOP 徽标（TOP1~TOP10），仅排行榜页生效
    Array.prototype.forEach.call(box.querySelectorAll('.row'), function(r, i){
      var ix = r.querySelector('.idx'); if (!ix) return;
      var no = i + 1;
      if (no <= 10){
        ix.textContent = 'TOP' + no;
        ix.className = 'idx hot' + (no <= 3 ? ' g' + no : '');
        ix.title = '火热 TOP' + no;
      } else {
        ix.textContent = no;
      }
    });
    if (!n){
      box.innerHTML = '<div class="msg">这个榜单里的歌都是翻唱/播不出来的版本，已全部过滤。</div>';
      return;
    }
    var total = (j && j.total) || 0, per = (j && j.per) || BOARD_PER;
    state.chartTotal = total;
    var more = list.length > 0 && (page * per < total) && n < 600;
    if (more){
      var btn = document.createElement('button');
      btn.className = 'more'; btn.type = 'button';
      btn.textContent = '加载更多（' + n + ' / ' + total + '）';
      btn.onclick = function(){ loadBoardPage(page + 1); };
      box.appendChild(btn);
    } else {
      var tip = document.createElement('div');
      tip.className = 'msg'; tip.style.padding = '12px 16px';
      tip.style.textAlign = 'center';
      tip.textContent = '已全部加载 · 共 ' + n + ' 首';
      box.appendChild(tip);
    }
  })
  .catch(function(){
    if (box.__gen !== gen) return;
    var old = box.querySelector('button.more'); if (old) old.remove();
    if (page === 1){
      box.innerHTML = '<div class="msg">榜单加载失败，检查网络后重试</div>';
    } else {
      var btn = document.createElement('button');
      btn.className = 'more'; btn.type = 'button'; btn.textContent = '重试';
      btn.onclick = function(){ loadBoardPage(page); };
      box.appendChild(btn);
    }
  });
}

// ================= 全局搜索（内置多平台音源，洛雪式分组） =================
/* 内置音源：软件自带的平台搜索适配器，不需要用户导入任何音源即可搜到歌 */
function bsUrl(s, row, noSwitch){
  // 原样取链优先；失败才走严格匹配的自动换源（绝不换 DJ/翻唱）。
  // row 传入后带上歌名/歌手/专辑/时长供后端严格校验。
  // noSwitch=1 用于下载：下载必须是原曲本身，不能下到同名的另一个版本。
  if (noSwitch){
    return get('/api/builtin/url?plat=' + encodeURIComponent(s.source)
               + '&id=' + encodeURIComponent(s.id));
  }
  return urlTrySwitch(s.source, s.id, row || null);
}
// ===== 版本过滤 + 不可播黑名单（build188）=====
// 用户 2026-11-22：「还有无法播放的，什么翻唱的全部踢出去」。
// ① 翻唱/DJ/伴奏等非原版条目直接不进列表（后端也过滤一遍，前端这层是兜底）；
// ② 点下去确实取不到链 / 链接失效的歌，从列表移除并记住，下次搜到也不再摆出来。
var ALT_CJK = ['翻唱','伴奏','伴唱','纯音乐','清唱','和声','消音','片段','铃声',
  '试听','口水','慢摇','演唱会','女声版','男声版','童声版','钢琴版','吉他版',
  '古筝','二胡','八音盒','音乐盒','喊麦','舞曲版','混音版','改版','dj版'];
var ALT_LATIN = ['remix','cover','instrumental','karaoke','acoustic','stripped',
  'nightcore','mashup','bootleg','dj','demo','live'];

// 用户搜索词本身含版本词（搜「XX 翻唱」）→ 不过滤，否则等于把用户要的东西全删了
function queryWantsAlt(){
  var q = String(state.curQuery || '').toLowerCase();
  if (!q) return false;
  var all = ALT_CJK.concat(ALT_LATIN);
  for (var i = 0; i < all.length; i++) if (q.indexOf(all[i]) >= 0) return true;
  return false;
}
function isAltName(name){
  var s = String(name || '');
  if (!s) return false;
  var low = s.toLowerCase();
  // 英文版本词只在括号内认：「Live Forever」这类原曲不能被误杀
  var inner = '';
  s.replace(/[\(（\[【]([^\)）\]】]*)[\)）\]】]/g, function(_, x){
    inner += ' ' + String(x).toLowerCase(); return _;
  });
  var i;
  for (i = 0; i < ALT_CJK.length; i++) if (inner.indexOf(ALT_CJK[i]) >= 0) return true;
  for (i = 0; i < ALT_LATIN.length; i++) if (inner.indexOf(ALT_LATIN[i]) >= 0) return true;
  // 中文强特征词出现在任何位置都算
  for (i = 0; i < ALT_CJK.length; i++) if (low.indexOf(ALT_CJK[i]) >= 0) return true;
  // 结尾「- xxx版」，但「原版 / 正式版」不算
  var m = /[-－–]\s*([^-－–]{0,12}版)\s*$/.exec(s);
  if (m && m[1].indexOf('原版') < 0 && m[1].indexOf('正式版') < 0) return true;
  return false;
}

var BAD_KEY = 'yl_bad_tracks';
function badMap(){
  try { return JSON.parse(localStorage.getItem(BAD_KEY) || '{}') || {}; }
  catch (e) { return {}; }
}
function isBadTrack(id){ return !!(id && badMap()[id]); }
function markBadTrack(id){
  if (!id) return;
  var m = badMap();
  if (m[id]) return;
  m[id] = Date.now();
  // 只留最近 400 条，避免本地存储无限涨
  var keys = Object.keys(m);
  if (keys.length > 400){
    keys.sort(function(a, b){ return m[a] - m[b]; });
    keys.slice(0, keys.length - 400).forEach(function(k){ delete m[k]; });
  }
  try { localStorage.setItem(BAD_KEY, JSON.stringify(m)); } catch (e) {}
}
function clearBadTracks(){
  try { localStorage.removeItem(BAD_KEY); } catch (e) {}
  showTip('已清空不可播记录，重新搜索即可再试这些歌。');
}
// 软失败（限流/超时/网络抖动）不记黑名单，否则会误杀本来能播的歌
function isHardFail(err){
  return !/限流|超时|网络|timeout|连接|稍后/i.test(String(err || ''));
}

function bsRow(s, i, playable, chart){
  if (playable === undefined) playable = true;
  // build188：翻唱/DJ/伴奏 + 已确认播不出来的，直接不返回这一行
  // 2026-11-29：榜单(chart=true)忠实展示官方排名，只跳过 alt 判定；
  // 黑名单 isBadTrack 仍生效（用户手动标记播不出的歌）。搜索/歌单分支不变。
  if (!chart && !queryWantsAlt() && isAltName(s.name)) return null;
  if (isBadTrack(s.source + ':' + s.id)) return null;
  var d = document.createElement('div');
  d.className = 'row';
  // 榜单行是官方排名：播放失败只提示、不删行（否则 VIP 曲点一首少一首）
  d.dataset.chart = chart ? '1' : '';
  d.dataset.id = s.source + ':' + s.id;
  if (state.cur && d.dataset.id === state.cur) d.classList.add('playing');
  d.dataset.cn = s.name; d.dataset.cs = s.singer; d.dataset.dln = s.name;
  // 换源要用当前歌的完整信息做严格匹配（歌名/歌手/专辑/时长），都在行上带着
  d.dataset.album = s.album || ''; d.dataset.dur = s.duration || 0;
  // 落雪式四列：歌曲名 / 艺术家 / 专辑名 / 时长。平台来源放到歌曲名下的副行，
  // 专辑名独立成列（meta 副行不再重复显示专辑）。
  d.innerHTML =
      '<span class="idx">'+(i+1)+'</span>'
    + (s.pic ? '<img src="'+esc(s.pic)+'" loading="lazy" onerror="this.outerHTML=&quot;<span class=ph>♪</span>&quot;">'
             : '<span class="ph">♪</span>')
    + '<span class="meta"><div class="t">'+esc(s.name)+'</div>'
    + '<div class="s">'+esc(srcLabel(s.srcName || s.source))+'</div></span>'
    + '<span class="col art">'+esc(s.singer || '未知歌手')+'</span>'
    + '<span class="col alb">'+esc(s.album || '—')+'</span>'
    + '<span class="col dur">'+(s.duration ? fmtTime(s.duration) : '—')+'</span>'
    + '<span class="ops">'
    + '<button class="btn play">'+(playable ? '试听' : '取链受限')+'</button>'
    + '<button class="btn dl">'+(playable ? '下载' : '—')+'</button>'
    + '<button class="btn fav">收藏</button></span>';
  if (playable){
    d.querySelector('.play').onclick = function(){ bsPlay(d, s); };
    d.querySelector('.dl').onclick = function(){ bsDownload(d, s); };
  } else {
    d.querySelector('.play').className = 'btn play warnbtn';
    d.querySelector('.play').title = '该平台只提供搜索，取直链需授权接口（可在「音源管理」导入带取链能力的音源）';
    d.querySelector('.dl').disabled = true;
  }
  d.querySelector('.fav').onclick = function(){ bsFav(this, d, s); };
  return d;
}
function bsPlay(d, s){
  if (d.dataset.pv){ playRow(d); return; }
  var seq = ++state.playSeq;   // 切歌后丢弃旧取链结果，避免串到上一首
  // build324：点播这一刻就锁队列。取链失败要顺着这个队列往下播，
  // 但自动连播进来的行已在队列里，不能按当前可见视图重锁（会串台/跳第一首）。
  if (!(state.queueRows && state.queueRows.indexOf(d) >= 0)){
    lockQueue(d);
    state.queueCurId = d.dataset.id || null;
    state.queuePos = state.queueRows.indexOf(d);
  }
  var b = d.querySelector('.play');
  // 2026-11-29「第一时间感知」：0ms 三重反馈——按钮转圈、当前行高亮、顶部常驻提示，
  // 取链静默期(2~5s 甚至更久)界面全程有动静，不再被当成 BUG。
  if (b){ b.textContent = '取链中…'; b.disabled = true; b.classList.add('loading'); }
  d.classList.add('fetching');
  showTipWait('正在查找可用音源，请稍候…');
  var slowT = setTimeout(function(){
    if (seq === state.playSeq && d.classList.contains('fetching'))
      showTipWait('音源响应有点慢，还在找…');
  }, 8000);
  function endFetch(){
    clearTimeout(slowT);
    d.classList.remove('fetching');
    if (b) b.classList.remove('loading');
  }
  bsUrl(s, d).then(function(u){
    endFetch();
    if (seq !== state.playSeq){
      if (b){ b.textContent = '试听'; b.disabled = false; }
      // 已有更新的取链在跑，等待提示归它管，这里不能清（否则新歌的提示被抹掉）
      return;
    }
    if (!u.ok){
      // build188：确认取不到链（不是限流/网络抖动）→ 从列表踢掉并记住。
      // 2026-11-29：榜单(chart)行是官方排名，播不了也保留行、只给明确原因，
      // 不写黑名单、不移除，避免 VIP 老歌榜「点一首少一首」。
      if (isHardFail(u.err)){
        if (b){ b.textContent = '试听'; b.disabled = false; }
        if (d.dataset.chart === '1'){
          // 榜单是官方排名：播不了也保留行、给明确原因，但继续按顺序播后面的歌
          showTip('应版权方要求，暂不提供试听，请见谅', 'rainbow');
          nextAfterUnplayable(d, null, false);
        } else {
          nextAfterUnplayable(d, failMsg(u, '这首取不到播放直链') + '，已跳过。', true);
        }
        return;
      }
      if (b){ b.textContent = '无直链'; b.disabled = false; b.title = failMsg(u, '取链失败'); b.className = 'btn play warnbtn'; }
      // build324：没有直链不等于队列到此为止，保留这行，直接接着播剩余曲目
      nextAfterUnplayable(d, failMsg(u, '这首暂时取不到播放直链') + '，已跳过。', false);
      return;
    }
    hideTip();   // 取链成功，撤掉等待提示，交给播放条
    d.dataset.pv = u.url; d.dataset.dlu = u.url;
    markSwitched(d, u);   // 自动换到同款版本时，播放条显示实际在播的歌
    if (b){ b.textContent = '试听'; b.disabled = false; }
    // 标出这条直链是谁取的（脚本音源 / 内置），用户一眼知道音源有没有在干活
    if (u.via){
      var sm = d.querySelector('.meta .s');
      if (sm && !sm.querySelector('.chain-dot')){
        var sp = document.createElement('span');
        sp.className = 'chain-dot';
        sp.title = '直链由已导入音源「'+u.via+'」取回';
        sp.textContent = ' · 链 '+u.via;
        sm.appendChild(sp);
      }
    }
    playRow(d);
  }).catch(function(){
    // 取链异常兜底：清掉等待状态与常驻提示，别把行永久卡在「取链中…」
    endFetch();
    if (seq === state.playSeq) hideTip();   // 同上：别清掉更新取链的等待提示
    if (b){ b.textContent = '失败'; b.disabled = false; }
  });
}
function bsDownload(d, s){
  var b = d.querySelector('.dl');
  if (!b || b.dataset.busy === '1') return;
  b.dataset.busy = '1'; b.disabled = true; b.textContent = '取链…';
  // 下载不自动换源：必须下原曲，不能「下载 A 结果下了同名 B 版」
  bsUrl(s, null, 1).then(function(u){
    if (!u.ok){
      b.textContent = '无直链'; b.disabled = false; b.dataset.busy = '0'; b.title = u.err || '取链失败';
      // 用户反馈「点击下载无直连提示」：以前只把按钮文字改成「无直链」，
      // 在密密麻麻的列表里根本看不见，点了像没反应。这里补一条明确的顶部提示。
      showTip(u.err || '这首暂时取不到下载直链，可到「音源管理」导入取链音源');
      return;
    }
    // 下载与播放共用同一条直链，避免「下载 A、播放 B」
    d.dataset.dlu = u.url; d.dataset.pv = u.url; d.dataset.dln = s.name;
    b.dataset.busy = '0'; b.disabled = false; b.textContent = '下载';
    startDownload(d);
  }).catch(function(){ b.textContent = '取链失败'; b.disabled = false; b.dataset.busy = '0'; });
}
function bsFav(btn, d, s){
  btn.textContent = '…';
  // 不去预取直链：库里只存「平台 + 平台内 id」，播放时按需取链（有缓存，第二次瞬开）
  libFav({ plat: s.source, sid: s.id, name: s.name, singer: s.singer,
           album: s.album, pic: s.pic, duration: s.duration }, btn);
  btn.className = 'btn fav done';
}

// 落雪式音源 tab：聚合搜索 + 各平台（来自后端 platforms()）
function initSearchTabs(){
  var bar = document.getElementById('search_src_tabs');
  if (!bar || state.gsrcReady) return;
  state.gsrcReady = true;
  var tabs = [{id:'all', name:'全部曲库'}];
  get('/api/builtin/platforms').then(function(r){
    (r && r.list || []).forEach(function(p){ tabs.push({id:p.id, name:srcLabel(p.name)}); });
  }).catch(function(){}).then(function(){
    bar.innerHTML = '';
    tabs.forEach(function(t){
      var b = document.createElement('button');
      b.className = 'stab' + (t.id === state.gsrc ? ' on' : '');
      b.textContent = t.name; b.dataset.p = t.id;
      b.onclick = function(){
        state.gsrc = t.id;
        bar.querySelectorAll('.stab').forEach(function(x){ x.classList.remove('on'); });
        b.classList.add('on');
        doGSearch();
      };
      bar.appendChild(b);
    });
  });
  document.querySelectorAll('#search_types .stype').forEach(function(b){
    b.onclick = function(){
      state.gtype = b.dataset.t;
      document.querySelectorAll('#search_types .stype').forEach(function(x){ x.classList.remove('on'); });
      b.classList.add('on');
      doGSearch();
    };
  });
}

// 搜索到的歌单 → 复用发现页的 pl-grid 卡片渲染（点开走 openPlaylist）
function renderSearchPlaylists(box, list){
  if (!list || !list.length){
    box.innerHTML = '<div class="msg">没有找到相关歌单，试试「歌曲」标签。</div>';
    return;
  }
  box.className = 'pl-grid';
  box.innerHTML = '';
  list.forEach(function(p){
    var c = document.createElement('div');
    c.className = 'pl-card';
    c.dataset.pid = p.id; c.dataset.nm = p.name;
    c.innerHTML = '<div class="pl-cover"><img src="'+esc(p.cover)+'" loading="lazy"'
      + ' onerror="this.outerHTML=&quot;<div class=&quot;pl-ph&quot;>♪</div>&quot;"></div>'
      + '<div class="pl-name">'+esc(p.name)+'</div>'
      + '<div class="pl-by">'+esc(p.creator || '未知')+'</div>'
      + '<div class="pl-stat"><span>♪ '+fmtCount(p.trackCount)+'</span>'
      + '<span>🎧 '+fmtCount(p.playCount)+'</span></div>';
    c.onclick = function(){ openPlaylist(c.dataset.pid, c.dataset.nm); };
    box.appendChild(c);
  });
}

function doGSearch(){
  var q = ($('#gq').value || '').trim();
  if (!q) return;
  state.gq = q;
  state.curQuery = q;          // build188：翻唱过滤要知道用户搜的是什么
  initSearchTabs();
  libPost('search_add', { q: q }).catch(function(){});   // 记进「我的 · 最近搜索」
  var head = document.getElementById('search_head');
  var box = document.getElementById('search_rows');
  setView('search');
  if (!box) return;
  box.className = 'rows-box';
  var src = state.gsrc, type = state.gtype;

  // 落雪式「歌单」tab：按关键词搜歌单，渲染成卡片网格
  if (type === 'songlist'){
    setHeadHtml(head, '「'+esc(q)+'」的歌单 <small>按名称搜索</small>');
    box.innerHTML = '<div class="msg">搜索歌单中…</div>';
    get('/api/builtin/search_playlists?q=' + encodeURIComponent(q) + '&limit=30')
    .then(function(r){ renderSearchPlaylists(box, (r && r.list) || []); })
    .catch(function(){ box.innerHTML = '<div class="msg warn">歌单搜索失败：网络连接异常。</div>'; });
    return;
  }

  // 歌曲 tab：选了具体音源就只搜该源（同源取链），聚合则搜默认多平台
  var plats = (src && src !== 'all') ? src : 'wy,kw,fs';
  setHeadHtml(head, '「'+esc(q)+'」的搜索结果 <small>搜索中…</small>');
  var api = '/api/builtin/search?q=' + encodeURIComponent(q)
    + '&limit=30&plats=' + encodeURIComponent(plats);
  box.innerHTML = '<div class="msg">搜索中…</div>';
  get(api)
  .then(function(r){
    if (!document.getElementById('search_rows')) return;
    var groups = r.groups || [];
    if (!groups.length){
      var why = (r.errs && r.errs.length) ? ('<br><small>'+esc(r.errs[0])+'</small>') : '';
      box.innerHTML = '<div class="msg">没有找到「'+esc(q)+'」'+why+'</div>';
      return;
    }
    var total = 0;
    groups.forEach(function(g){ total += (g.list || []).length; });
    box.innerHTML = '';
    var shown = 0;
    groups.forEach(function(g){
      var wrap = document.createElement('div');
      wrap.className = 'grp';
      var col = g.color || '#3f95b8';
      var pb = (g.play !== false);
      var rows = (g.list || []).map(function(s, i){
        return bsRow(s, i, pb);            // build188：翻唱/播不出的返回 null
      }).filter(Boolean);
      if (!rows.length) return;            // 整组都被过滤掉就不显示这个平台
      wrap.innerHTML = '<div class="grp-h"><i style="background:'+esc(col)+'"></i>'
        + esc(srcLabel(g.name)) + (pb ? '' : '<span class="tag chain">仅搜索</span>')
        + (g.byScript ? '<span class="tag chain" title="取链交给已导入的音源">链 · '+esc(g.byScript)+'</span>' : '')
        + '<small>' + rows.length + ' 首</small></div>';
      rows.forEach(function(row, i){
        row.querySelector('.idx').textContent = (i + 1);   // 过滤后序号要连号
        wrap.appendChild(row);
      });
      shown += rows.length;
      box.appendChild(wrap);
    });
    if (!shown){
      box.innerHTML = '<div class="msg">「'+esc(q)+'」只搜到翻唱/伴奏或播不出来的版本，已全部过滤。<br>'
        + '<small>想听翻唱版的话，在关键词里加「翻唱」再搜一次。</small></div>';
      var h0 = document.getElementById('search_rows');
      if (h0) setHeadHtml(head, '「'+esc(q)+'」的搜索结果 <small>0 首</small>');
      return;
    }
    setHeadHtml(head, '「'+esc(q)+'」的搜索结果 '
      + '<small>' + groups.length + ' 个平台 · ' + shown + ' 首</small>');
  }).catch(function(){
    if (document.getElementById('search_rows'))
      box.innerHTML = '<div class="msg warn">搜索失败：网络连接异常。</div>';
  });
}
$('#ggo').onclick = doGSearch;
$('#gq').onkeydown = function(e){ if (e.key === 'Enter') doGSearch(); };

// ================= 本地列表 =================
function loadLocal(){
  var v = document.getElementById('v_local');
  fetch('/api/local_list').then(function(r){ return r.json(); }).then(function(j){
    var songs = (j && j.result) || [];
    var nimp = (j && j.imported) || 0;
    if (!v) return;
    v.innerHTML = '';
    v.appendChild(impBar(nimp));
    var rowsBox = document.createElement('div');
    rowsBox.className = 'rows-box';
    v.appendChild(rowsBox);
    if (!songs.length){
      rowsBox.innerHTML = '<div class="msg">还没有音乐，点上方「导入歌曲」或「导入文件夹」添加\n（也会自动扫描桌面与音乐库）</div>';
      return;
    }
    songs.forEach(function(s, i){
      var d = document.createElement('div');
      d.className = 'row' + (s.ok === false ? ' gone' : '');
      d.dataset.pv = '/local/file?i=' + s.i; d.dataset.id = 'L' + s.i;
      if (state.cur && d.dataset.id === state.cur) d.classList.add('playing');
      d.dataset.path = s.p || ''; d.dataset.imp = s.imported || 0;
      d.dataset.cn = s.name; d.dataset.cs = '';
      d.innerHTML =
        '<span class="idx">'+(i+1)+'</span>' +
        '<span class="ph">♪</span>' +
        '<span class="meta"><div class="t">'+esc(s.name)
          + (s.imported ? '<span class="tagimp">已导入</span>' : '') + '</div>' +
        '<div class="s">'+(s.ok === false ? '文件不存在' : '本地文件')+'</div></span>' +
        '<span class="col dur">'+(s.ok === false ? '—' : fmtSize(s.size))+'</span>' +
        '<span class="ops">' +
        (s.ok === false ? '' : '<button class="btn play">播放</button>') +
        (s.imported ? '<button class="btn irm">移除</button>' : '') + '</span>';
      var pb = d.querySelector('.play');
      if (pb) pb.onclick = function(){ playRow(d); };
      var rb = d.querySelector('.irm');
      if (rb) rb.onclick = function(){
        rb.textContent = '…';
        get('/api/import/del?p=' + encodeURIComponent(d.dataset.path)).then(function(){
          loadLocal();
        });
      };
      rowsBox.appendChild(d);
    });
  }).catch(function(e){
    if (v) v.innerHTML = '<div class="msg">加载失败：'+esc(e)+'</div>';
  });
}

// ================= 导入音乐（导入歌曲 / 导入文件夹） =================
function impBar(nimp){
  var bar = document.createElement('div');
  bar.id = 'impbar';
  bar.innerHTML =
      '<button class="btn imp" id="imp_files">＋ 导入歌曲</button>'
    + '<button class="btn imp" id="imp_dir">＋ 导入文件夹</button>'
    + '<span id="impcount">' + (nimp ? '已导入 ' + nimp + ' 首'
                                     : '导入你自己的音乐') + '</span>'
    + '<span class="sp"></span>'
    + (nimp ? '<button class="btn imp warn" id="imp_clear">清空导入</button>' : '');
  bar.querySelector('#imp_files').onclick = function(){ doImport('files', this); };
  bar.querySelector('#imp_dir').onclick = function(){ doImport('dir', this); };
  var cb = bar.querySelector('#imp_clear');
  // 不用 confirm()：内嵌 WebEngine 默认不弹原生对话框，点了会毫无反应
  if (cb) cb.onclick = function(){
    if (this.dataset.ask !== '1'){
      this.dataset.ask = '1';
      this.textContent = '再点确认清空';
      var b = this;
      setTimeout(function(){
        if (b.dataset.ask === '1'){ b.dataset.ask = '0'; b.textContent = '清空导入'; }
      }, 4000);
      return;
    }
    this.textContent = '…';
    get('/api/import/clear').then(function(){ loadLocal(); });
  };
  return bar;
}

function doImport(kind, btn){
  var t0 = btn.textContent;
  btn.textContent = '选择中…';
  btn.disabled = true;
  get('/api/import/pick?kind=' + kind).then(function(j){
    btn.disabled = false; btn.textContent = t0;
    if (!j.ok){ showTip(j.err || '无法打开选择对话框'); return; }
    if (!j.added){
      showTip(j.found ? '这些曲目已经在列表里了' : '没有选中音频文件');
      return;
    }
    showTip('已导入 ' + j.added + ' 首，点「播放」即可试听');
    loadLocal();
  }).catch(function(){
    btn.disabled = false; btn.textContent = t0;
    showTip('导入失败');
  });
}

// ================= 我的：歌单 / 播放历史 / 最近搜索 / 我下载的 =================
var MY_TABS = [['pl','歌单'], ['hist','播放历史'], ['search','最近搜索'], ['dl','我下载的']];
state.my = { tab:'pl', pid:'', data:null, dragPid:'' };

// ===== 全局排列：自由拖动 / 按时间 / 按类型 / 恢复默认 =====
// 全局布置：一条常驻排列栏 + 一套挂在 document 上的事件委托 + 一个观察器，
// 覆盖所有视图里（含异步追加）的 .row，不再按页面各写一份。
// 只改显示顺序，不改音乐库数据；偏好与手动顺序存 localStorage。
state.listSort = (function(){
  try { return localStorage.getItem('yl_list_sort') || 'manual'; } catch(e){ return 'manual'; }
})();
state.songOrder = (function(){
  try { return JSON.parse(localStorage.getItem('yl_song_order') || '{}') || {}; }
  catch(e){ return {}; }
})();
state.dragRow = null;
state.dragPl = '';

function saveListPref(){
  try {
    localStorage.setItem('yl_list_sort', state.listSort);
    localStorage.setItem('yl_song_order', JSON.stringify(state.songOrder));
  } catch(e){}
}
// 「我的」按页 + 歌单分开存；其它视图按视图名存。全局共用同一份配置。
function listKey(){
  if (state.view === 'my') return state.my.tab + '|' + (state.my.pid || '');
  return state.view + '|';
}
function listTime(s){ return +(s && (s.t || s.time || s.add_time || s.duration)) || 0; }
function listType(s){
  if (!s) return '';
  return s.plat || s.source || String(s.id || '').split(':')[0] ||
         (/\.(\w+)$/.exec(s.name || '') || ['',''])[1].toLowerCase();
}
// 数据层排序（「我的」页 renderMy 用）：返回排好序的新数组，不改后端数据
function orderedSongs(list){
  var a = (list || []).slice(), mode = state.listSort, i;
  if (mode === 'manual'){
    var ord = state.songOrder[listKey()] || [], pos = {};
    for (i = 0; i < ord.length; i++) pos[ord[i]] = i;
    var known = [], rest = [];
    a.forEach(function(s){ (s && pos[s.id] !== undefined ? known : rest).push(s); });
    known.sort(function(x, y){ return pos[x.id] - pos[y.id]; });
    return known.concat(rest);
  }
  if (mode === 'time') return a.sort(function(x, y){ return listTime(y) - listTime(x); });
  if (mode === 'type') return a.sort(function(x, y){
    var c = listType(x).localeCompare(listType(y));
    return c || (listTime(y) - listTime(x));
  });
  return a;
}

// ---- 全局 DOM 层：任何视图、任何异步追加的行都自动纳入 ----
function globalRowBox(){
  var v = document.getElementById('v_' + state.view);
  if (!v) return null;
  var boxes = v.querySelectorAll('.rows-box, #my_box'), best = null, n = 0;
  for (var i = 0; i < boxes.length; i++){
    var c = boxes[i].querySelectorAll('.row').length;
    if (c > n){ n = c; best = boxes[i]; }
  }
  return best;
}
function rowTime(r){
  var m = /(\d{4})-(\d{2})-(\d{2})/.exec(r.dataset.at || '');
  if (m) return +(m[1] + m[2] + m[3]);
  var d = r.querySelector('.col.dur'), t = d ? d.textContent.trim() : '';
  var mm = /^(\d+):(\d+)$/.exec(t);
  return mm ? (+mm[1]) * 60 + (+mm[2]) : 0;
}
function rowType(r){
  var id = r.dataset.id || '', pre = id.split(':')[0];
  if (pre && pre !== id) return pre;
  var ext = /\.(\w+)(?:\?|$)/.exec(r.dataset.pv || '');
  return (ext ? ext[1] : (r.dataset.dlsrc || r.dataset.cs || '')).toLowerCase();
}
function clearDropMarks(){
  document.querySelectorAll('.row.drop-before').forEach(function(x){
    x.classList.remove('drop-before'); });
}
function saveOrderFromDom(box){
  if (!box) return;
  var ids = [];
  box.querySelectorAll('.row').forEach(function(r){
    var id = r.dataset.id || '';
    if (id) ids.push(id);            // 无 id 的行不进顺序，避免空串污染排序
  });
  state.songOrder[listKey()] = ids;
  saveListPref();
  if (state.view === 'my'){ _lastOrderSig = ''; renderMy(); }
}
var _lastOrderSig = '';
function applyGlobalOrder(){
  // 「我的」页由 orderedSongs 用数据层字段（t/add_time/duration）排好序，
  // 这里 DOM 层若再按 rowTime(data-at/时长列) 重排会把正确顺序改坏（libRow 无 data-at）。
  // 我的页跳过 DOM 重排，只对其它视图生效。
  if (state.view === 'my') return;
  var box = globalRowBox(); if (!box) return;
  var rows = Array.prototype.slice.call(box.querySelectorAll('.row'));
  if (!rows.length) return;
  var mode = state.listSort, target = rows.slice(), i;
  if (mode === 'manual'){
    var ord = state.songOrder[listKey()] || [], pos = {};
    for (i = 0; i < ord.length; i++) if (pos[ord[i]] === undefined) pos[ord[i]] = i;
    var known = [], rest = [];
    target.forEach(function(r){ (pos[r.dataset.id || ''] !== undefined ? known : rest).push(r); });
    known.sort(function(a, b){ return pos[a.dataset.id || ''] - pos[b.dataset.id || '']; });
    target = known.concat(rest);
  } else if (mode === 'time'){
    target.sort(function(a, b){ return rowTime(b) - rowTime(a); });
  } else if (mode === 'type'){
    target.sort(function(a, b){
      return rowType(a).localeCompare(rowType(b)) || (rowTime(b) - rowTime(a)); });
  }
  var sig = mode + '|' + target.map(function(r){ return r.dataset.id || ''; }).join(',');
  if (sig === _lastOrderSig) return;      // 已排好：避免观察器反复重排
  _lastOrderSig = sig;
  var more = box.querySelector('button.more');
  for (i = 0; i < target.length; i++) box.insertBefore(target[i], more || null);
}
function syncGlobalRows(){
  var v = document.getElementById('v_' + state.view); if (!v) return;
  var on = (state.listSort === 'manual');
  v.querySelectorAll('.row').forEach(function(r){
    r.draggable = on; r.classList.toggle('grab', on);
  });
  applyGlobalOrder();
}
// 排序入口：从右键二级菜单调用。自由拖动是默认（manual），
// 所以菜单里只有 按时间 / 按类型 / 恢复默认，不再有顶部常驻栏。
function setListSort(mode){
  state.listSort = mode;
  saveListPref();
  _lastOrderSig = '';
  if (state.view === 'my') renderMy();
  else syncGlobalRows();
}
function resetListSort(){
  state.listSort = 'manual';
  state.songOrder = {};             // 清掉所有视图的手动顺序
  saveListPref();
  _lastOrderSig = '';
  if (state.view === 'my') renderMy();
  else setView(state.view);         // 重新渲染 = 回到后端默认顺序
}

// 拖动用事件委托挂在 document 上：动态追加的行不用逐个绑定，全局生效。
function _dragRowOf(ev){
  var t = ev.target;
  return (t && t.closest) ? t.closest('.row') : null;
}
function _sameBox(a, b){
  var box = globalRowBox();
  return !!box && box.contains(a) && box.contains(b);
}
document.addEventListener('dragstart', function(ev){
  var r = _dragRowOf(ev);
  if (state.listSort !== 'manual' || !r || !r.classList.contains('grab')) return;
  state.dragRow = r; r.classList.add('drag');
  try { ev.dataTransfer.effectAllowed = 'move';
        ev.dataTransfer.setData('text/plain', r.dataset.id || ''); } catch(e){}
}, true);
document.addEventListener('dragover', function(ev){
  var r = _dragRowOf(ev);
  if (state.listSort !== 'manual' || !state.dragRow || !r
      || r === state.dragRow || !_sameBox(state.dragRow, r)) return;
  ev.preventDefault();
  clearDropMarks(); r.classList.add('drop-before');
}, true);
document.addEventListener('dragleave', function(ev){
  var r = _dragRowOf(ev); if (r) r.classList.remove('drop-before');
}, true);
document.addEventListener('drop', function(ev){
  var r = _dragRowOf(ev), src = state.dragRow;
  if (!src || !r || !_sameBox(src, r)) return;
  ev.preventDefault();
  clearDropMarks();
  var box = r.parentNode;
  if (src !== r && box) box.insertBefore(src, r);
  src.classList.remove('drag');
  state.dragRow = null;
  saveOrderFromDom(box);
  applyGlobalOrder();
}, true);
document.addEventListener('dragend', function(){
  // drop 已把 state.dragRow 清空，用类名兜底清掉半透明态，避免残留。
  document.querySelectorAll('.row.drag').forEach(function(x){
    x.classList.remove('drag'); });
  state.dragRow = null; clearDropMarks();
}, true);

var _layoutTimer = null;
function initGlobalLayout(){
  var view = document.getElementById('view');
  if (view && window.MutationObserver){
    new MutationObserver(function(){
      clearTimeout(_layoutTimer);
      _layoutTimer = setTimeout(syncGlobalRows, 50);
    }).observe(view, { childList:true, subtree:true });
  }
  syncGlobalRows();
}

// 中间歌单列（三栏）：和老 plbar 的 chip 共用同一份 state.my.data。
// 只做「切换/新建/改名/删除」，拖动排序沿用 plbar（那里仍保留，避免重复实现）。
function renderMidbar(){
  if (!midbarVisible(state.view)) return;
  var list = document.getElementById('mb_list');
  if (!list) return;
  var d = state.my.data || {};
  var pls = d.playlists || [];
  var h = '';
  for (var i = 0; i < pls.length; i++){
    var p = pls[i];
    h += '<div class="mbitem' + (p.id === state.my.pid ? ' on' : '')
       + '" data-pid="' + esc(p.id) + '" title="点切换 · 双击改名">'
       + '<span class="n">' + esc(p.name) + '</span>'
       + '<span class="c">' + ((p.songs || []).length) + '</span>'
       + '<span class="x" title="删除歌单">×</span></div>';
  }
  list.innerHTML = h || '<div class="myempty" style="font-size:11px;padding:16px 4px">还没有歌单</div>';

  var items = list.querySelectorAll('.mbitem');
  for (var k = 0; k < items.length; k++) bindMbitem(items[k], pls);

  // 「我的歌单」同样可自由拖动排序：后端 pl_order 接口本来就有，这里接回中间栏
  for (var q = 0; q < items.length; q++) (function(it){
    var pid = it.dataset.pid;
    it.draggable = true;
    it.classList.add('grab');
    it.ondragstart = function(ev){
      state.dragPl = pid; it.classList.add('drag');
      try { ev.dataTransfer.effectAllowed = 'move';
            ev.dataTransfer.setData('text/plain', pid); } catch(e){}
    };
    it.ondragend = function(){
      it.classList.remove('drag');
      list.querySelectorAll('.drop-before').forEach(function(x){
        x.classList.remove('drop-before'); });
    };
    it.ondragover = function(ev){ ev.preventDefault(); it.classList.add('drop-before'); };
    it.ondragleave = function(){ it.classList.remove('drop-before'); };
    it.ondrop = function(ev){
      ev.preventDefault(); it.classList.remove('drop-before');
      var from = state.dragPl;
      if (!from || from === pid) return;
      var ids = [];
      for (var z = 0; z < pls.length; z++) ids.push(pls[z].id);
      var a = ids.indexOf(from), b = ids.indexOf(pid);
      if (a < 0 || b < 0) return;
      ids.splice(a, 1); ids.splice(b, 0, from);
      libPost('pl_order', { ids: ids }).then(function(){ loadMy(); });
    };
  })(items[q]);

  // build253：#mb_tabs 已删除（用户要求），tab 只用内容区顶部 .mytab。
  var nb = document.getElementById('mb_new');
  if (nb && !nb._bound){ nb._bound = 1; nb.onclick = newPlaylist; }
}
// 从中间栏（我的 / 歌单详情都显示）点歌单名或 tab：统一切回「我的」视图。
// setView('my') 内部已会 showMy()→loadMy()，不重复拉；已在 my 视图则直接刷新数据。
function gotoMy(){
  if (state.view !== 'my') setView('my');
  else loadMy();
}

function bindMbitem(it, pls){
  var pid = it.dataset.pid;
  var p = null;
  for (var i = 0; i < pls.length; i++) if (pls[i].id === pid) p = pls[i];
  it.onclick = function(ev){
    if (ev.target.classList.contains('x')) return;
    state.my.tab = 'pl';
    state.my.pid = pid;
    // ★ 中间栏在「我的 / 歌单详情」都显示：从歌单详情点收藏列表名，必须把
    //   第三屏切回「我的」，否则内容区还停在刚才点开的在线歌单，队列也跟着串。
    gotoMy();
  };
  it.querySelector('.x').onclick = function(ev){
    ev.stopPropagation();
    if (!p) return;
    if (it.dataset.arm !== '1'){
      it.dataset.arm = '1';
      it.classList.add('arm');
      showTip('再点一次就删除歌单「' + p.name + '」（歌不会从硬盘删）');
      setTimeout(function(){ it.dataset.arm = ''; it.classList.remove('arm'); }, 2500);
      return;
    }
    libPost('pl_del', { pid: pid }).then(function(){
      state.my.pid = '';
      showTip('已删除歌单「' + p.name + '」');
      loadMy();
    });
  };
  var n = it.querySelector('.n');
  n.ondblclick = function(ev){
    ev.stopPropagation();
    inlineInput(n, p ? p.name : '', function(v){
      if (v === null || !v){ renderMidbar(); return; }
      libPost('pl_rename', { pid: pid, name: v }).then(function(r){
        if (r && r.ok){ showTip('已改名为「' + v + '」'); loadMy(); }
        else { showTip((r && r.err) || '改名失败'); renderMidbar(); }
      });
    });
  };
}

function libPost(act, extra){
  var body = { act: act };
  if (extra) for (var k in extra) body[k] = extra[k];
  return fetch('/api/lib', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify(body)
  }).then(function(r){ return r.json(); });
}

// 把任意来源的曲目整理成音乐库要的结构
function libSong(s){
  var id = String(s.id || '');
  var parts = id.split(':');
  var plat = s.plat || (parts.length > 1 ? parts[0] : (s.source || ''));
  var sid = s.sid || (parts.length > 1 ? parts.slice(1).join(':') : id);
  return { id: id, plat: plat, sid: sid,
           name: s.name || '', singer: s.singer || '', album: s.album || '',
           pic: s.pic || '', duration: s.duration || s.dur || 0,
           url: s.url || '' };
}

function platName(p){
  return srcLabel(({ wy:'网易云', kw:'酷我', kg:'酷狗', fs:'云音乐' })[p] || (p || ''));
}

// ================= 会员卡（登录 / 额度 / 开通） =================
state.mem = { view:null, timer:null };

function memPost(url, data){
  return fetch(url, {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify(data || {})
  }).then(function(r){ return r.json(); });
}

function fmtLeft(n){
  if (n === -1) return '不限';
  return (n === undefined || n === null) ? '—' : (n + ' 次');
}

function loadMemCard(cb){
  get('/api/member').then(function(r){
    if (r && r.ok){ state.mem.view = r.data; renderMemCard(); }
    if (cb) cb(r && r.data);
  }).catch(function(){ if (cb) cb(null); });
}

function renderMemCard(){
  var box = document.getElementById('mem_card');
  if (!box) return;
  var v = state.mem.view;
  if (!v){ box.innerHTML = ''; return; }

  // 桌面软件全功能免费：会员卡只承担「账号身份 + 其它产品导流」，
  // 不再出现套餐 / 开通 / 续费 / 价格 / 二维码。
  var productsBtn = '<button class="primary" id="mc_products">更多产品</button>';
  var bindProducts = function(){
    var b = document.getElementById('mc_products');
    if (b) b.onclick = openProducts;
  };

  if (!v.logged_in){
    box.innerHTML =
        '<div class="top"><span class="who">全功能免费</span>'
      + '<span class="badge">不限次数</span><span class="sp"></span>'
      + '<button id="mc_login">登录账号</button>'
      + productsBtn + '</div>'
      + '<div class="row2">桌面软件全部功能免费、不限次数；登录同一账号，'
      + '可在我们的其它产品间同步数据。</div>';
    document.getElementById('mc_login').onclick = openMemLogin;
    bindProducts();
    return;
  }

  var m = v.member || {};
  var vip = !!m.is_vip;
  box.innerHTML =
      '<div class="top"><span class="who">' + esc(v.username || '') + '</span>'
    + '<span class="badge' + (vip ? ' vip' : '') + '">'
    + (vip ? '会员' : '已登录') + '</span>'
    + '<span class="sp"></span>'
    + '<button id="mc_refresh">刷新</button>'
    + productsBtn
    + '<button id="mc_out">退出</button></div>'
    + '<div class="row2">全部功能免费 · 不限次数　'
    + '这个账号在我们的其它产品通用</div>';

  document.getElementById('mc_refresh').onclick = function(){
    var b = this; b.disabled = true; b.textContent = '刷新中';
    get('/api/member/refresh').then(function(){
      setTimeout(function(){ loadMemCard(); }, 600);
    }).catch(function(){ loadMemCard(); });
  };
  bindProducts();
  document.getElementById('mc_out').onclick = function(){
    memPost('/api/member/logout', {}).then(function(){
      loadMemCard(); showTip('已退出登录');
    });
  };
}

function openMemLogin(){
  var box = document.getElementById('mem_card');
  if (!box) return;
  box.innerHTML =
      '<div class="top"><span class="who">登录会员账号</span><span class="sp"></span>'
    + '<button id="mc_cancel">取消</button></div>'
    + '<div class="line"><input id="mc_u" placeholder="账号" autocomplete="username">'
    + '<input id="mc_p" type="password" placeholder="密码" autocomplete="current-password">'
    + '<button class="primary" id="mc_go">登录</button></div>'
    + '<div class="row2" id="mc_msg">用亚蓝官网的账号密码登录（同一套账号）</div>';
  var msg = function(t){ var d = document.getElementById('mc_msg'); if (d) d.innerHTML = esc(t); };
  var go = function(){
    var u = (document.getElementById('mc_u').value || '').trim();
    var p = document.getElementById('mc_p').value || '';
    if (!u || !p) return msg('账号和密码都要填');
    var b = document.getElementById('mc_go');
    b.disabled = true; b.textContent = '登录中';
    memPost('/api/member/login', { username:u, password:p }).then(function(j){
      if (j && j.ok){
        state.mem.view = j.view; renderMemCard();
        showTip('已登录：' + (j.username || u));
      } else {
        b.disabled = false; b.textContent = '登录';
        msg((j && j.msg) || '登录失败');
      }
    }).catch(function(){
      b.disabled = false; b.textContent = '登录';
      msg('连不上服务器，检查网络后重试');
    });
  };
  document.getElementById('mc_cancel').onclick = renderMemCard;
  document.getElementById('mc_go').onclick = go;
  document.getElementById('mc_p').onkeydown = function(e){ if (e.keyCode === 13) go(); };
  var iu = document.getElementById('mc_u'); if (iu) iu.focus();
}

function openProducts(){
  var box = document.getElementById('mem_card');
  if (!box) return;
  box.innerHTML =
      '<div class="top"><span class="who">更多亚蓝产品</span><span class="sp"></span>'
    + '<button id="mc_cancel">返回</button></div>'
    + '<div class="line" id="mc_plist"><span class="row2">读取中…</span></div>';
  document.getElementById('mc_cancel').onclick = renderMemCard;
  get('/api/products').then(function(r){
    var list = (r && r.products) || [];
    var el = document.getElementById('mc_plist');
    if (!el) return;
    if (!list.length){
      el.innerHTML = '<span class="row2">暂时打不开，稍后再试</span>';
      return;
    }
    el.innerHTML = '';
    list.forEach(function(p){
      var d = document.createElement('div');
      d.className = 'plan';
      d.innerHTML = '<b>' + esc(p.name) + '</b><span>' + esc(p.desc || '') + '</span>';
      d.onclick = function(){
        get('/api/open_url?u=' + encodeURIComponent(p.url || ''));
      };
      el.appendChild(d);
    });
  }).catch(function(){
    var el = document.getElementById('mc_plist');
    if (el) el.innerHTML = '<span class="row2">连不上服务器，稍后再试</span>';
  });
}

function memHint(){
  // 下载失败时把人带到「我的」，会员卡闪一下作为提示
  setView('my');
  setTimeout(function(){
    var box = document.getElementById('mem_card');
    if (!box) return;
    box.classList.remove('flash');
    void box.offsetWidth;
    box.classList.add('flash');
  }, 60);
}

function showMy(){
  var box = document.getElementById('v_my');
  if (!document.getElementById('my_tabs')){
    box.innerHTML = '<div id="mem_card"></div><div id="my_tabs"></div>'
                  + '<div id="my_box"></div>';
  }
  loadMemCard();
  // 第一次打开先显示本地缓存（立刻可见），1 秒后拿服务端的最新值覆盖一次，
  // 避免用户看到几分钟前甚至上一个人的快照
  setTimeout(function(){ loadMemCard(); }, 1000);
  loadMy();
}

// 切回窗口时刷一次会员状态（跨产品账号身份，桌面端全功能免费）
var _memFocusTs = 0;
window.addEventListener('focus', function(){
  var now = Date.now();
  if (now - _memFocusTs < 30000) return;
  _memFocusTs = now;
  if (state.mem.view && state.mem.view.logged_in) loadMemCard();
});

function loadMy(){
  get('/api/lib/all').then(function(r){
    state.my.data = (r && r.data)
      || { playlists:[], history:[], searches:[], downloads:[] };
    var pls = state.my.data.playlists || [];
    var has = false;
    for (var i = 0; i < pls.length; i++) if (pls[i].id === state.my.pid) has = true;
    if (!has) state.my.pid = pls.length ? pls[0].id : '';
    renderMy();
    renderMidbar();
  }).catch(function(){
    var b = document.getElementById('my_box');
    if (b) b.innerHTML = '<div class="myempty">读取音乐库失败，稍后再试</div>';
  });
}

function renderMy(){
  var tabs = document.getElementById('my_tabs');
  var box = document.getElementById('my_box');
  if (!tabs || !box) return;
  var h = '';
  for (var i = 0; i < MY_TABS.length; i++){
    h += '<button class="mytab' + (state.my.tab === MY_TABS[i][0] ? ' on' : '')
       + '" data-t="' + MY_TABS[i][0] + '">' + MY_TABS[i][1] + '</button>';
  }
  tabs.innerHTML = h + '<span class="sp"></span>'
    + '<button class="mytab" id="lib_exp" title="把全部歌单导出成 JSON 文件（换机/备份）">导出</button>'
    + '<button class="mytab" id="lib_imp" title="从 JSON 文件导入歌单（同名合并）">导入</button>';
  bindLibTransfer();
  var bs = tabs.querySelectorAll('.mytab');
  for (var j = 0; j < bs.length; j++){
    bs[j].onclick = (function(b){
      // 切分页时重新拉一次：刚播完/刚收藏的数据才能立刻看到
      return function(){ state.my.tab = b.dataset.t; loadMy(); };
    })(bs[j]);
  }
  var d = state.my.data || {};
  if (state.my.tab === 'pl') renderPlaylists(box, d);
  else if (state.my.tab === 'hist') renderHistory(box, d);
  else if (state.my.tab === 'search') renderSearches(box, d);
  else renderDownloads(box, d);
}

// ===== 歌单导出 / 导入（换机、备份；不依赖登录，也不走浏览器下载）=====
function bindLibTransfer(){
  var ex = document.getElementById('lib_exp');
  if (ex && !ex._bound){ ex._bound = 1; ex.onclick = libExport; }
  var im = document.getElementById('lib_imp');
  if (im && !im._bound){
    im._bound = 1;
    im.onclick = function(){
      var inp = document.getElementById('lib_imp_file');
      if (!inp){
        inp = document.createElement('input');
        inp.type = 'file';
        inp.accept = '.json,application/json';
        inp.id = 'lib_imp_file';
        inp.style.display = 'none';
        document.body.appendChild(inp);
        inp.onchange = function(){
          var f = inp.files && inp.files[0];
          inp.value = '';
          if (f) libImportFile(f);
        };
      }
      inp.click();
    };
  }
}

function libExport(){
  libPost('export', {}).then(function(r){
    if (r && r.ok) showTip('已导出到桌面：' + (r.name || '我的歌单.json'));
    else showTip((r && r.err) || '导出失败');
  }).catch(function(){ showTip('导出失败，稍后再试'); });
}

function libImportFile(file){
  var fr = new FileReader();
  fr.onload = function(){
    var o = null;
    try { o = JSON.parse(String(fr.result || '')); } catch(e){}
    if (!o || !o.playlists || !o.playlists.length){ showTip('文件里没有歌单'); return; }
    get('/api/lib/all').then(function(r){
      var cur = ((r && r.data) || {}).playlists || [];
      var byName = {};
      for (var i = 0; i < cur.length; i++) byName[cur[i].name] = cur[i].id;
      libImportRun(o.playlists, 0, byName, { pl:0, song:0, dup:0 });
    }).catch(function(){ showTip('读取当前歌单失败'); });
  };
  fr.readAsText(file, 'utf-8');
}

function libImportRun(pls, i, byName, stat){
  if (i >= pls.length){
    showTip('导入完成：新增歌单 ' + stat.pl + ' 个、歌曲 ' + stat.song + ' 首'
            + (stat.dup ? '（跳过重复 ' + stat.dup + ' 首）' : ''));
    loadMy();
    return;
  }
  var p = pls[i] || {};
  var name = String(p.name || '导入歌单').slice(0, 30);
  var pid = byName[name];
  var ensure = pid ? Promise.resolve({ ok:true, playlist:{ id:pid } })
    : libPost('pl_add', { name:name }).then(function(r){
        if (r && r.ok && r.playlist){ stat.pl++; byName[name] = r.playlist.id; }
        return r;
      });
  ensure.then(function(r){
    var id = (r && r.playlist && r.playlist.id) || byName[name];
    if (!id){ libImportRun(pls, i + 1, byName, stat); return; }
    var songs = p.songs || [];
    var n = 0;
    (function next(){
      if (n >= songs.length){ libImportRun(pls, i + 1, byName, stat); return; }
      var s = songs[n++];
      libPost('song_add', { pid:id, song:s }).then(function(rr){
        if (rr && rr.ok) stat.song++;
        else if (rr && rr.dup) stat.dup++;
        next();
      }).catch(function(){ next(); });
    })();
  }).catch(function(){ libImportRun(pls, i + 1, byName, stat); });
}

// 音乐库里的曲目行（播放时按需取链，取到就记住）
function libRow(s, i, pl, isDl){
  var d = document.createElement('div');
  d.className = 'row';
  d.dataset.id = s.id || '';
  if (state.cur && d.dataset.id === state.cur) d.classList.add('playing');
  // 2026-11-04 二次修复：「我下载的」一律指向本地保存的那一份，
  // 不再以 s.path 是否为空为条件。早期版本下载时没记录 path，若这里回退到
  // s.url（网络直链），就会出现「下载的是 A、播放的是 B」甚至点播放没反应。
  // 后端 /api/dl/file 先按 id 取真实保存路径，取不到再按歌名在下载目录找回。
  var localUrl = isDl
      ? '/api/dl/file?id=' + encodeURIComponent(s.id || '')
        + '&n=' + encodeURIComponent(s.name || '') : '';
  d.dataset.pv = localUrl || (s.url || '');
  d.dataset.dlu = d.dataset.pv;
  if (localUrl) d.dataset.local = '1';
  d.dataset.cn = s.name || '';
  d.dataset.cs = s.singer || '';
  // 自由拖动由全局事件委托接管（initGlobalLayout），这里不再单独绑定。
  var sub = s.album || platName(s.plat) || '';
  d.innerHTML =
      '<span class="idx">' + (i + 1) + '</span>'
    + (s.pic ? '<img src="' + esc(s.pic) + '" loading="lazy" '
             + 'onerror="this.outerHTML=&quot;<span class=ph>♪</span>&quot;">'
             : '<span class="ph">♪</span>')
    + '<span class="meta"><div class="t">' + esc(s.name) + '</div>'
    + '<div class="s">' + esc(sub) + '</div></span>'
    + '<span class="col art">' + esc(s.singer || '未知歌手') + '</span>'
    + '<span class="col dur">' + (s.duration ? fmtTime(s.duration) : '—') + '</span>'
    + '<span class="ops"><button class="btn play">播放</button>'
    + (pl ? '<button class="btn rm">移出</button>' : '')
    + '</span>';
  d.querySelector('.play').onclick = function(){ libPlay(d, s); };
  var rm = d.querySelector('.rm');
  if (rm) rm.onclick = function(){
    libPost('song_del', { pid: pl.id, sid: s.id }).then(function(){
      showTip('已从「' + pl.name + '」移出');
      loadMy();
    });
  };
  return d;
}

function libPlay(d, s){
  if (d.dataset.pv){ playRow(d); return; }
  if (!s.plat || !s.sid){
    showTip('这条没有可播放的来源，重新在搜索里找一次吧');
    return;
  }
  var b = d.querySelector('.play');
  if (b){ b.textContent = '…'; b.disabled = true; }
  // 带自动换源兜底：本源取不到时按严格匹配找同款其它版本（不换 DJ/翻唱）
  urlTrySwitch(s.plat, s.sid, d).then(function(u){
    if (!u || !u.ok){
      if (b){ b.textContent = '无直链'; b.disabled = false; }
      showTip(failMsg(u, '取不到直链'));
      return;
    }
    d.dataset.pv = u.url; d.dataset.dlu = u.url;
    markSwitched(d, u);
    if (b){ b.textContent = '播放'; b.disabled = false; }
    playRow(d);
  }).catch(function(){
    if (b){ b.textContent = '失败'; b.disabled = false; }
  });
}

function renderPlaylists(box, d){
  var pls = d.playlists || [];
  var cur = null;
  for (var i = 0; i < pls.length; i++) if (pls[i].id === state.my.pid) cur = pls[i];
  // build253：按用户要求删掉内容区上方的横排歌单标签（#plbar / ＋新建歌单）。
  // 歌单切换、新建、改名、删除统一走左侧「我的歌单」列（#mb_list，build251）；
  // 拖动排序随之移除，数据层（state.my / 后端 pl_* 接口）不变。
  box.innerHTML = '';

  if (!cur){
    var e = document.createElement('div');
    e.className = 'myempty';
    e.innerHTML = '还没有歌单。在左侧「我的歌单」点 ＋ 新建一个，'
                + '之后在搜索 / 发现 / 排行榜里点「收藏」就会存进去。';
    box.appendChild(e);
    return;
  }
  var songs = orderedSongs(cur.songs || []);
  var head = document.createElement('div');
  head.className = 'myhint';
  head.innerHTML = '当前歌单「<b>' + esc(cur.name) + '</b>」· ' + songs.length + ' 首';
  box.appendChild(head);
  if (!songs.length){
    var e2 = document.createElement('div');
    e2.className = 'myempty';
    e2.innerHTML = '这个歌单还是空的。<br>去搜首歌，点右侧「收藏」就会进来。';
    box.appendChild(e2);
    return;
  }
  for (var s = 0; s < songs.length; s++) box.appendChild(libRow(songs[s], s, cur));
}

function bindChip(c, pls){
  var pid = c.dataset.pid;
  var p = null;
  for (var i = 0; i < pls.length; i++) if (pls[i].id === pid) p = pls[i];
  c.onclick = function(ev){
    if (ev.target.classList.contains('x')) return;
    state.my.pid = pid;
    renderMy();
  };
  c.querySelector('.x').onclick = function(ev){
    ev.stopPropagation();
    if (!p) return;
    // 第一次点只是「上膛」：避免误删，也不依赖 confirm（QtWebEngine 里不可靠）
    if (c.dataset.arm !== '1'){
      c.dataset.arm = '1';
      c.style.borderColor = '#f0a882';
      c.querySelector('.x').style.color = '#b8541c';
      c.querySelector('.x').textContent = '!';
      showTip('再点一次就删除歌单「' + p.name + '」（歌不会从硬盘删）');
      setTimeout(function(){
        c.dataset.arm = '';
        c.style.borderColor = '';
        var x = c.querySelector('.x');
        if (x){ x.style.color = ''; x.textContent = '×'; }
      }, 2500);
      return;
    }
    libPost('pl_del', { pid: pid }).then(function(){
      state.my.pid = '';
      showTip('已删除歌单「' + p.name + '」');
      loadMy();
    });
  };
  c.querySelector('.n').ondblclick = function(ev){
    ev.stopPropagation();
    var n = c.querySelector('.n');
    var holder = n;
    c.style.cursor = 'text';
    inlineInput(holder, p ? p.name : '', function(v){
      c.style.cursor = '';
      if (v === null || !v){ renderMy(); return; }
      libPost('pl_rename', { pid: pid, name: v }).then(function(r){
        if (r && r.ok){ showTip('已改名为「' + v + '」'); loadMy(); }
        else { showTip((r && r.err) || '改名失败'); renderMy(); }
      });
    });
  };
  c.ondragstart = function(ev){
    state.my.dragPid = pid;
    c.classList.add('drag');
    try { ev.dataTransfer.setData('text/plain', pid); } catch (e){}
  };
  c.ondragend = function(){ c.classList.remove('drag'); };
  c.ondragover = function(ev){ ev.preventDefault(); };
  c.ondrop = function(ev){
    ev.preventDefault();
    var from = state.my.dragPid;
    if (!from || from === pid) return;
    var ids = [];
    for (var i = 0; i < pls.length; i++) ids.push(pls[i].id);
    var a = ids.indexOf(from), b = ids.indexOf(pid);
    if (a < 0 || b < 0) return;
    ids.splice(a, 1); ids.splice(b, 0, from);
    libPost('pl_order', { ids: ids }).then(function(){ loadMy(); });
  };
}

function newPlaylist(){
  // build253：旧 plbar 已删除，统一复用 build251 的左侧歌单列就地命名流程。
  if (typeof window.ctxNewPlaylist === 'function'){
    window.ctxNewPlaylist();
    return;
  }
  var bar = document.getElementById('plbar');
  var btn = document.getElementById('pl_new');
  if (!bar || !btn || btn.style.display === 'none') return;
  var holder = document.createElement('span');
  holder.className = 'plchip';
  holder.style.padding = '0 8px';
  holder.style.borderStyle = 'solid';
  holder.style.borderColor = '#3f95b8';
  bar.insertBefore(holder, btn);
  btn.style.display = 'none';
  inlineInput(holder, '我的歌单', function(v){
    btn.style.display = '';
    if (holder.parentNode) holder.parentNode.removeChild(holder);
    if (v === null || !v) return;
    libPost('pl_add', { name: v }).then(function(r){
      if (r && r.ok){ state.my.pid = r.playlist.id; showTip('已新建「' + v + '」'); loadMy(); }
      else showTip((r && r.err) || '新建失败');
    });
  });
}

// 二次点击确认（替代 confirm：QtWebEngine 默认不弹原生对话框）
function armConfirm(btn, label, fn){
  if (!btn) return;
  if (btn.dataset.arm === '1'){
    btn.dataset.arm = '';
    btn.textContent = btn.dataset.old || btn.textContent;
    btn.style.borderColor = '';
    btn.style.color = '';
    fn();
    return;
  }
  btn.dataset.arm = '1';
  btn.dataset.old = btn.textContent;
  btn.textContent = label;
  btn.style.borderColor = '#f0a882';
  btn.style.color = '#b8541c';
  setTimeout(function(){
    if (btn.dataset.arm === '1'){
      btn.dataset.arm = '';
      btn.textContent = btn.dataset.old || btn.textContent;
      btn.style.borderColor = '';
      btn.style.color = '';
    }
  }, 2500);
}

// 行内输入（替代 prompt：QtWebEngine 的 prompt 不可靠）
function inlineInput(host, val, onDone){
  var inp = document.createElement('input');
  inp.className = 'plin';
  inp.value = val || '';
  host.innerHTML = '';
  host.appendChild(inp);
  try { inp.focus(); inp.select(); } catch (e){}
  var done = false;
  function finish(ok){
    if (done) return;
    done = true;
    var v = (inp.value || '').replace(/^\s+|\s+$/g, '');
    onDone(ok ? v : null);
  }
  inp.onkeydown = function(ev){
    if (ev.key === 'Enter'){ ev.preventDefault(); finish(true); }
    else if (ev.key === 'Escape'){ ev.preventDefault(); finish(false); }
  };
  inp.onblur = function(){ finish(true); };
  return inp;
}

function renderHistory(box, d){
  var list = orderedSongs(d.history || []);
  var h = '<div class="myhint">共 ' + list.length + ' 条播放记录';
  if (list.length) h += ' · <button class="myclear" id="hist_clr">清空记录</button>';
  h += '</div>';
  box.innerHTML = h;
  var c = document.getElementById('hist_clr');
  if (c) c.onclick = function(){
    armConfirm(c, '确定清空？', function(){
      libPost('hist_clear').then(function(){ showTip('播放记录已清空'); loadMy(); });
    });
  };
  if (!list.length){
    var e = document.createElement('div');
    e.className = 'myempty';
    e.textContent = '还没有播放记录。听过的歌会自动记在这里。';
    box.appendChild(e);
    return;
  }
  for (var i = 0; i < list.length; i++) box.appendChild(libRow(list[i], i, null));
}

function renderSearches(box, d){
  var list = d.searches || [];
  var h = '<div class="myhint">最近搜过 ' + list.length + ' 个关键词';
  if (list.length) h += ' · <button class="myclear" id="srch_clr">清空</button>';
  h += '</div>';
  box.innerHTML = h;
  var c = document.getElementById('srch_clr');
  if (c) c.onclick = function(){
    libPost('search_clear').then(function(){ showTip('已清空搜索记录'); loadMy(); });
  };
  if (!list.length){
    var e = document.createElement('div');
    e.className = 'myempty';
    e.textContent = '还没有搜索记录。';
    box.appendChild(e);
    return;
  }
  var wrap = document.createElement('div');
  wrap.style.cssText = 'display:flex;flex-wrap:wrap;gap:8px;padding:4px 0 10px';
  list.forEach(function(x){
    var b = document.createElement('button');
    b.className = 'plchip';
    b.innerHTML = '<span class="n">' + esc(x.q) + '</span>';
    b.onclick = function(){
      document.getElementById('gq').value = x.q;
      doGSearch();
    };
    wrap.appendChild(b);
  });
  box.appendChild(wrap);
}

function renderDownloads(box, d){
  var list = orderedSongs(d.downloads || []);
  var h = '<div class="myhint">共 ' + list.length + ' 首已下载';
  h += ' · <button class="myclear" id="dl_dir">打开下载文件夹</button>';
  if (list.length) h += ' · <button class="myclear" id="dl_clr">清空列表</button>';
  h += '</div>';
  box.innerHTML = h;
  document.getElementById('dl_dir').onclick = function(){
    get('/api/open_dir').catch(function(){});
  };
  var c = document.getElementById('dl_clr');
  if (c) c.onclick = function(){
    armConfirm(c, '确定清空？', function(){
      libPost('dl_clear').then(function(){ showTip('下载列表已清空'); loadMy(); });
    });
  };
  if (!list.length){
    var e = document.createElement('div');
    e.className = 'myempty';
    e.textContent = '还没有下载过歌曲。在搜索结果里点「下载」即可。';
    box.appendChild(e);
    return;
  }
  for (var i = 0; i < list.length; i++) box.appendChild(libRow(list[i], i, null, true));
}

// 收藏：弹窗选歌单（build223：不再写死塞第一个歌单，用户要看得见存到哪）
function pickPlaylist(song, s, btn){
  var pls = (state.my.data && state.my.data.playlists) || [];
  var ov = document.createElement('div');
  ov.style.cssText = 'position:fixed;left:0;top:0;right:0;bottom:0;z-index:99999;'
    + 'background:rgba(6,18,26,.55);display:flex;align-items:center;justify-content:center;';
  var box = document.createElement('div');
  box.style.cssText = 'width:420px;max-width:92%;max-height:84vh;overflow:auto;background:#fff;'
    + 'border-radius:14px;padding:20px 22px 16px;box-shadow:0 20px 60px rgba(0,0,0,.35);'
    + 'font:14px/1.6 "Microsoft YaHei",sans-serif;color:#243640;';
  var h = '<div style="font-size:16px;font-weight:700;margin-bottom:4px;color:#12333f">'
    + '收藏到哪个歌单？</div>'
    + '<div style="font-size:13px;color:#5b6e78;margin-bottom:12px">《'
    + esc(song.name || '') + '》</div><div id="__pls" style="display:flex;'
    + 'flex-direction:column;gap:6px;margin-bottom:14px">';
  if (!pls.length) h += '<div style="font-size:13px;color:#8a9aa2">还没有歌单，下面输入名字新建一个</div>';
  for (var i = 0; i < pls.length; i++){
    var p = pls[i];
    h += '<button class="__pl" data-pid="' + esc(p.id) + '" style="text-align:left;'
      + 'padding:9px 12px;border:1px solid #d4e0e5;border-radius:8px;background:#f4f8fa;'
      + 'color:#2c4a57;cursor:pointer;font-size:14px">' + esc(p.name)
      + ' <span style="color:#8a9aa2;font-size:12px">（' + ((p.songs || []).length)
      + ' 首）</span></button>';
  }
  h += '</div><div style="display:flex;gap:8px;border-top:1px solid #e6eef1;padding-top:14px">'
    + '<input id="__newpl" placeholder="新歌单名" style="flex:1;padding:7px 10px;'
    + 'border:1px solid #d4e0e5;border-radius:8px;font-size:14px;min-width:0">'
    + '<button id="__mk" style="padding:7px 12px;border-radius:8px;border:1px solid #1a8fa8;'
    + 'background:#1a8fa8;color:#fff;cursor:pointer;font-size:13px;white-space:nowrap">新建并收藏</button>'
    + '<button id="__cancel" style="padding:7px 12px;border-radius:8px;border:1px solid #d4e0e5;'
    + 'background:#f4f8fa;color:#3c5b67;cursor:pointer;font-size:13px">取消</button></div>';
  box.innerHTML = h;
  ov.appendChild(box);
  document.body.appendChild(ov);
  function done(){ if (ov.parentNode) ov.parentNode.removeChild(ov); }
  function put(pid, pname){
    libPost('song_add', { pid: pid, song: s }).then(function(r){
      if (r && r.ok){
        if (btn) btn.textContent = '已收藏 ✓';
        showTip('已收藏到「' + pname + '」');
      } else if (r && r.dup){
        if (btn) btn.textContent = '已在歌单';
        showTip('这首已经在「' + pname + '」里了');
      } else {
        showTip((r && r.err) || '收藏失败');
      }
    }).catch(function(){ showTip('收藏失败，稍后再试'); });
    done();
  }
  var pbs = box.querySelectorAll('.__pl');
  for (var k = 0; k < pbs.length; k++){
    (function(b){
      b.onclick = function(){
        var pid = b.getAttribute('data-pid');
        var pname = '';
        for (var j = 0; j < pls.length; j++) if (pls[j].id === pid) pname = pls[j].name;
        put(pid, pname);
      };
    })(pbs[k]);
  }
  document.getElementById('__cancel').onclick = done;
  ov.onclick = function(e){ if (e.target === ov) done(); };
  var mk = function(){
    var inp = document.getElementById('__newpl');
    var nm = (inp.value || '').replace(/^\s+|\s+$/g, '');
    if (!nm){ showTip('先填歌单名'); return; }
    libPost('pl_add', { name: nm }).then(function(x){
      if (x && x.ok) put(x.playlist.id, x.playlist.name);
      else showTip((x && x.err) || '新建歌单失败');
    }).catch(function(){ showTip('新建歌单失败'); });
  };
  document.getElementById('__mk').onclick = mk;
  document.getElementById('__newpl').onkeydown = function(e){ if (e.keyCode === 13) mk(); };
}

function libFav(song, btn){
  var s = libSong(song);
  // 每次弹窗前拉最新歌单，刚建的歌单也能选到
  get('/api/lib/all').then(function(r){
    var d = (r && r.data) || {};
    if (state.my) state.my.data = d;
    pickPlaylist(song, s, btn);
  }).catch(function(){ pickPlaylist(song, s, btn); });
}

// 播放时记一条历史（不阻塞界面）
function recordHist(row){
  if (!row) return;
  var name = row.dataset.cn || '';
  if (!name) return;
  var id = row.dataset.id || '';
  var parts = id.split(':');
  var plat = parts.length > 1 ? parts[0] : '';
  var sid = parts.length > 1 ? parts.slice(1).join(':') : id;
  if (!sid) return;
  var im = row.querySelector('img');
  libPost('hist_add', { song: {
    id: (plat ? plat + ':' : '') + sid, plat: plat, sid: sid,
    name: name, singer: row.dataset.cs || '',
    pic: (im && im.src) || '', url: row.dataset.pv || ''
  }}).catch(function(){});
}

// ================= 聚合音乐（本机播放接口 + 外部音源） =================
var lxTimer = null, collSig = null, _lastLx = null;   // null=强制首帧渲染
function stopLxPoll(){ if (lxTimer){ clearInterval(lxTimer); lxTimer = null; } }
function startLxPoll(){ stopLxPoll(); lxTick(); lxTimer = setInterval(lxTick, 1500); }
function lxTick(){
  get('/api/lx/state').then(function(j){
    _lastLx = j;
    if (state.view !== 'collect' && state.view !== 'source'){ stopLxPoll(); return; }
    renderCollect(j);
  }).catch(function(){});
}

// 音源页底部的 LX 折叠入口已按需求移除（2026-11-09）：不再挂按钮，
// 也不再因展开它而启动轮询。聚合音乐页的播放状态卡（showCollect）保持不变。

function showCollect(){
  document.getElementById('v_collect').innerHTML =
    '<div id="lxcard"><div class="ttl"><span class="dot"></span>正在读取播放状态…</div></div>'
    + '<div id="collist"></div>';
  collSig = null;
  startLxPoll();
}

function renderCollect(j){
  var card = document.getElementById('lxcard');
  if (!card) return;
  var cfg = (j && j.cfg) || {};
  var ok = !!(j && j.ok && j.data);
  var d = (j && j.data) || {};
  var h = '';
  h += '<div class="ttl"><span class="dot'+(ok?' on':'')+'"></span>聚合音乐'
     + '<span style="font-weight:normal;color:#767e88">（本机播放接口 '
     + esc(String(cfg.port || 23330)) + '）</span></div>';
  if (!j || !j.ok){
    h += '<div id="lxhint">' + esc(j && j.err ? j.err : '未连接本机播放器')
       + '<br>读取当前曲目与控制播放，需要播放器在设置里开启<b>本地接口服务</b>。'
       + '<br>本软件<b>不提供音源</b>，音源由用户自行准备，合规责任由用户自行承担'
       + '<div style="margin-top:6px">'
       + '<button class="act" id="lx_enable">一键开启（需重启播放器）</button> '
       + '<button class="act" id="lx_retry">重新检测</button></div></div>';
  } else {
    var pic = d.picUrl || '';
    h += '<div class="now">'
       + (pic ? '<img src="'+esc(pic)+'" onerror="this.outerHTML=&quot;<span class=ph>♪</span>&quot;">' : '<span class="ph">♪</span>')
       + '<div class="m"><div class="n">'+esc(d.name || '未在播放')+'</div>'
       + '<div class="a">'+esc(d.singer || '')+(d.albumName ? ' · '+esc(d.albumName) : '')+'</div>'
       + '<div class="ly">'+esc(d.lyricLineText || '')+'</div></div></div>';
    h += '<div id="lxctrls">'
       + '<button data-c="skip-prev" title="上一曲">⏮</button>'
       + '<button data-c="toggle">'+(d.status === 'playing' ? '⏸ 暂停' : '▶ 播放')+'</button>'
       + '<button data-c="skip-next" title="下一曲">⏭</button>'
       + '<button data-c="collect">'+(d.collect ? '★ 已收藏' : '☆ 收藏')+'</button>'
       + '<button class="act" id="lx_add">＋ 加入聚合</button>'
       + '<span style="color:#767e88">音量</span>'
       + '<input id="lx_vol" type="range" min="0" max="100" value="'+Math.round((d.volume==null?1:d.volume)*100)+'">'
       + '</div>';
  }
  card.innerHTML = h;
  var en = document.getElementById('lx_enable');
  if (en) en.onclick = function(){
    en.textContent = '写入中…';
    get('/api/lx/enable').then(function(r){
      en.textContent = r.ok ? ('已开启，请重启播放器（端口 ' + r.port + '）') : ('失败：' + (r.err||''));
    });
  };
  var rt = document.getElementById('lx_retry');
  if (rt) rt.onclick = function(){ lxTick(); };
  var ad = document.getElementById('lx_add');
  if (ad) ad.onclick = function(){
    ad.textContent = '加入中…';
    get('/api/lx/add').then(function(r){
      ad.textContent = r.ok ? '已加入 ✓' : ('失败：' + (r.err || r.msg || ''));
      collSig = null;                        // null ≠ 任何字符串 → 强制重绘聚合
      setTimeout(function(){ ad.textContent = '＋ 加入聚合'; }, 1200);
    });
  };
  card.querySelectorAll('#lxctrls button[data-c]').forEach(function(b){
    b.onclick = function(){
      var c = b.dataset.c;
      if (c === 'toggle'){
        c = (d.status === 'playing') ? 'pause' : 'play';
      }
      var q = '/api/lx/cmd?c=' + c;
      if (c === 'mute') q += '&mute=' + (d.mute ? 'false' : 'true');
      get(q).then(function(){ setTimeout(lxTick, 200); });
    };
  });
  var vol = document.getElementById('lx_vol');
  if (vol) vol.onchange = function(){
    get('/api/lx/cmd?c=volume&volume=' + this.value);
  };

  // ---- 聚合列表（内容变了才重建，避免闪烁） ----
  get('/api/collect/list').then(function(r){
    var items = r.result || [];
    var sig = items.map(function(x){ return x.id; }).join(',');
    if (sig === collSig) return;
    collSig = sig;
    renderCollist(items);
  }).catch(function(){});
}

function renderCollist(items){
  var box = document.getElementById('collist');
  if (!box) return;
  var h = '<div class="ch"><span>我的聚合</span><span class="sp"></span>'
        + '<span>' + items.length + ' 首</span>'
        + '<button class="act" id="cl_dir">打开下载目录</button></div>';
  if (!items.length){
    h += '<div class="msg">聚合还是空的。<br>在「发现 / 排行榜」点歌曲右侧「收藏」，也可在音源搜索结果或本地音乐里收藏。</div>';
  }
  items.forEach(function(it, i){
    var srcTxt = it.source === 'lx' ? '本机播放器' : (it.source === 'local' ? '本地' : '云音乐');
    h += '<div class="row" data-n="'+esc(it.name)+'" data-s="'+esc(it.singer||'')+'"'
       + ' data-pv="'+esc(it.pv || '')+'" data-id="'+esc(it.id || '')+'"'
       + ' data-dlu="'+esc(it.url || it.pv || '')+'" data-dln="'+esc(it.name)+'"'
       + ' data-cn="'+esc(it.name)+'" data-cs="'+esc(it.singer||'')+'">'
       + '<span class="idx">'+(i+1)+'</span>'
       + (it.pic ? '<img src="'+esc(it.pic)+'" onerror="this.outerHTML=&quot;<span class=ph>♪</span>&quot;">' : '<span class="ph">♪</span>')
       + '<span class="meta"><div class="t">'+esc(it.name)+'</div>'
       + '<div class="s"><i>'+esc(srcTxt)+'</i> · '+esc(it.singer||'未知歌手')
       + (it.album ? ' · '+esc(it.album) : '') + (it.dur ? ' · '+fmtTime(it.dur) : '') + '</div></span>'
       + '<span class="ops">'
       + (it.pv ? '<button class="btn ctry">试听</button>' : '')
       + ((it.url || it.pv) ? '<button class="btn dl">下载</button>'
                            : '<button class="btn dl nolink" title="点击了解为什么无法下载">无直链</button>')
       + '<button class="btn cplay">外部播放</button>'
       + '<button class="btn cdel">移除</button></span>'
       + '</div>';
  });
  box.innerHTML = h;
  var dirb = document.getElementById('cl_dir');
  if (dirb) dirb.onclick = function(){ fetch('/api/open_dir'); };
  box.querySelectorAll('.row').forEach(function(row){
    var tryb = row.querySelector('.ctry');
    if (tryb) tryb.onclick = function(){ playRow(row); };
    var dlb = row.querySelector('.dl');
    if (dlb) dlb.onclick = function(){ dlClick(row); };
    row.querySelector('.cplay').onclick = function(){
      get('/api/lx/play?name=' + encodeURIComponent(row.dataset.n)
          + '&singer=' + encodeURIComponent(row.dataset.s));
    };
    row.querySelector('.cdel').onclick = function(){
      // 列表与 items 同序，用序号定位 id
      var idx = Array.prototype.indexOf.call(box.querySelectorAll('.row'), row);
      var tid = (items[idx] || {}).id;
      if (!tid) return;
      get('/api/collect/del?id=' + encodeURIComponent(tid)).then(function(){
        collSig = null; renderCollect(_lastLx);
      });
    };
  });
}

// ================= 音源管理 =================
function initSources(){
  get('/api/sources').then(function(r){
    var list = r.result || [];
    var box = document.getElementById('srbox');
    if (!box) return;
    box.innerHTML =
      '<div class="srbar"><span>音源搜索</span>'
      + (list.length
          ? '<select id="sr_sel">' + list.map(function(x){
              return '<option value="'+esc(x.id)+'">'+esc(x.name)+'</option>';
            }).join('') + '</select>'
          : '<span class="none">（暂无可用搜索音源：在下方勾选启用，或先导入一个）</span>')
      + '<input id="sr_q" placeholder="歌名 / 歌手">'
      + '<button class="act" id="sr_go">搜索</button></div>'
      + '<div class="srbar2">'
      +   '<button class="act" id="sr_imp_file">＋ 本地导入</button>'
      +   '<button class="act" id="sr_imp_url">＋ 在线导入</button>'
      +   '<button class="act" id="sr_imp_txt">粘贴导入</button>'
      +   '<span class="sp"></span><span id="sr_stat"></span>'
      + '</div>'
      + '<div id="srpaste" class="hidden">'
      +   '<div class="ph" id="sr_paste_tip"></div>'
      +   '<textarea id="sr_ta" spellcheck="false"></textarea>'
      +   '<div class="pb"><button class="act" id="sr_ta_ok">导入</button>'
      +   '<button class="act gray" id="sr_ta_no">取消</button></div>'
      + '</div>'
      + '<div id="srph2" class="hidden"></div>';
    window._srcache = list;
    if (list.length){
      var sel = document.getElementById('sr_sel');
      var ph = document.getElementById('srph2');
      function _srIsPh(cur){
        return !!(cur && (cur.placeholder || cur.id === 'demo'
          || /示例/.test(cur.name || '')
          || (cur.base && /example|localhost|127\.0\.0\.1/.test(cur.base))));
      }
      window._srIsPh = _srIsPh;
      function srCheck(){
        var cur = list.filter(function(x){ return x.id === sel.value; })[0];
        if (_srIsPh(cur)){
          ph.innerHTML = '<b>⚠ 这是演示占位音源</b>：「' + esc(cur.name)
            + '」的接口地址是假域名（' + esc(cur.base || '') + '），搜索不会返回任何结果。'
            + '<br>把它替换成你的真实接口，或到「发现 / 排行榜」搜曲库、到「本地音乐」导入自己的音频。';
          ph.classList.remove('hidden');
        } else {
          ph.classList.add('hidden');
        }
      }
      sel.onchange = srCheck;
      srCheck();
      document.getElementById('sr_go').onclick = doSearch;
      document.getElementById('sr_q').onkeydown = function(e){
        if (e.key === 'Enter') doSearch();
      };
    }
    document.getElementById('sr_imp_file').onclick = function(){ srcImportPick(this); };
    document.getElementById('sr_imp_url').onclick = function(){ openPaste('url'); };
    document.getElementById('sr_imp_txt').onclick = function(){ openPaste('text'); };
    document.getElementById('sr_ta_no').onclick = function(){
      document.getElementById('srpaste').classList.add('hidden');
    };
    document.getElementById('sr_ta_ok').onclick = submitPaste;
    renderSources();
    initBadNote();
  }).catch(function(){});
}

// build188：不可播记录面板——显示条数 + 一键清空（清空后重新搜索才会再出现）
function initBadNote(){
  var n = document.getElementById('srbad_n');
  if (n){
    var k = Object.keys(badMap()).length;
    n.textContent = k ? ('（当前记住 ' + k + ' 首）') : '（当前没有记录）';
  }
  var clr = document.getElementById('srbad_clr');
  if (clr) clr.onclick = function(){ clearBadTracks(); initBadNote(); };
  var mg = document.getElementById('srbad_manage');
  if (mg && !mg._bound){ mg._bound = 1; mg.onclick = showBadList; }
  var ex = document.getElementById('srbad_export');
  if (ex && !ex._bound){ ex._bound = 1; ex.onclick = exportBadTracks; }
  var im = document.getElementById('srbad_import');
  if (im && !im._bound){ im._bound = 1; im.onclick = importBadTracks; }
}

// ---------- 不喜欢 / 黑名单管理（落雪式：手动拉黑 + 规则导入导出） ----------
function badListText(map){
  var ks = Object.keys(map || {});
  ks.sort(function(a, b){ return (map[b] || 0) - (map[a] || 0); });
  return ks.map(function(k){ return k + '  ' + new Date(map[k]).toLocaleString(); });
}
function showBadList(){
  var m = badMap();
  var lines = badListText(m);
  var ov = document.createElement('div');
  ov.style.cssText = 'position:fixed;left:0;top:0;right:0;bottom:0;z-index:99999;'
    + 'background:rgba(6,18,26,.55);display:flex;align-items:center;justify-content:center;';
  var box = document.createElement('div');
  box.style.cssText = 'width:520px;max-width:92%;max-height:80%;overflow:auto;background:#fff;'
    + 'border-radius:14px;padding:18px 20px 14px;box-shadow:0 20px 60px rgba(0,0,0,.35);'
    + 'font:13px/1.6 "Microsoft YaHei",sans-serif;color:#243640;';
  box.innerHTML = '<div style="font-size:15px;font-weight:700;color:#12333f;margin-bottom:3px">不喜欢 / 黑名单</div>'
    + '<div style="font-size:12px;color:#7d9a84;margin-bottom:10px">这些歌取不到链或被你标记为不喜欢，搜索时自动跳过。共 '
    + lines.length + ' 首：</div>'
    + '<div id="__badlist" style="max-height:340px;overflow:auto"></div>'
    + '<div style="text-align:right;margin-top:12px;display:flex;gap:8px;justify-content:flex-end">'
    + '<button id="__badexp" style="padding:6px 14px;border-radius:8px;border:1px solid #d4e0e5;background:#f4f8fa;color:#3c5b67;cursor:pointer">导出</button>'
    + '<button id="__badimp" style="padding:6px 14px;border-radius:8px;border:1px solid #d4e0e5;background:#f4f8fa;color:#3c5b67;cursor:pointer">导入</button>'
    + '<button id="__badclose" style="padding:6px 16px;border-radius:8px;border:1px solid #d4e0e5;background:#f4f8fa;color:#3c5b67;cursor:pointer">关闭</button></div>';
  ov.appendChild(box);
  document.body.appendChild(ov);
  function done(){ if (ov.parentNode) ov.parentNode.removeChild(ov); }
  box.querySelector('#__badclose').onclick = done;
  ov.onclick = function(e){ if (e.target === ov) done(); };
  var host = box.querySelector('#__badlist');
  lines.forEach(function(line){
    var id = line.split('  ')[0];
    var row = document.createElement('div');
    row.style.cssText = 'display:flex;align-items:center;gap:8px;padding:6px 8px;border-bottom:1px solid #eef3f0;';
    row.innerHTML = '<span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'
      + esc(line) + '</span><button style="padding:2px 10px;border-radius:6px;border:1px solid #e6d6c4;'
      + 'background:#fff;color:#a07a4e;cursor:pointer">移除</button>';
    row.querySelector('button').onclick = function(){
      var mm = badMap(); delete mm[id];
      try { localStorage.setItem(BAD_KEY, JSON.stringify(mm)); } catch (e){}
      row.parentNode.removeChild(row); initBadNote();
    };
    host.appendChild(row);
  });
  if (!lines.length) host.innerHTML = '<div style="color:#8a9a90;padding:16px;text-align:center">黑名单是空的</div>';
  box.querySelector('#__badexp').onclick = exportBadTracks;
  box.querySelector('#__badimp').onclick = importBadTracks;
}
function exportBadTracks(){
  var txt = JSON.stringify(badMap(), null, 2);
  try {
    var blob = new Blob([txt], {type:'application/json'});
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = '亚蓝音乐-黑名单.json';
    a.click();
    setTimeout(function(){ URL.revokeObjectURL(a.href); }, 2000);
    showTip('黑名单已导出');
  } catch (e){ showTip('导出失败：' + e.message); }
}
function importBadTracks(){
  var inp = document.createElement('input');
  inp.type = 'file'; inp.accept = '.json,application/json';
  inp.onchange = function(){
    var f = inp.files && inp.files[0];
    if (!f) return;
    var rd = new FileReader();
    rd.onload = function(){
      var incoming;
      try { incoming = JSON.parse(rd.result); } catch (e){ showTip('文件不是合法 JSON'); return; }
      if (!incoming || typeof incoming !== 'object' || Array.isArray(incoming)){
        showTip('黑名单格式应为 JSON 对象'); return;
      }
      var m = badMap(), n = 0;
      Object.keys(incoming).forEach(function(k){
        if (!m[k]){ m[k] = +incoming[k] || Date.now(); n++; }
      });
      try { localStorage.setItem(BAD_KEY, JSON.stringify(m)); } catch (e){}
      initBadNote();
      showTip('已导入 ' + n + ' 条黑名单规则');
    };
    rd.readAsText(f);
  };
  inp.click();
}
function dislikeCurrent(){
  var el = state.curEl;
  if (!el || !state.cur){ showTip('先点一首歌播放，再点「不喜欢」。'); return; }
  markBadTrack(el.dataset.id);
  var nm = el.dataset.cn || '';
  showTip('已把「' + nm + '」加入不喜欢，以后搜索会自动跳过。');
  // 自动播下一首
  if (typeof playNext === 'function') playNext();
  else { var nx = document.getElementById('pnext'); if (nx) nx.click(); }
}
document.getElementById('pdislike').onclick = dislikeCurrent;

// ---------------- 音源导入 ----------------
var srMode = 'text';
// 脚本型音源导入后要装进宿主跑初始化（会联网校验签名），慢的时候 40s+，
// 一直显示「导入中…」像卡死 → 3.5s 后换成「装载中…」并给一句解释。
function slowHint(btn){
  clearTimeout(btn._sh);
  btn._sh = setTimeout(function(){
    if (!btn.disabled) return;
    btn.textContent = '装载中…';
    showTip('正在把脚本装进宿主：首次装载要联网校验签名，网络慢时可能要 1 分钟，请稍等，别关窗口。');
  }, 3500);
}
function clearSlowHint(btn, t0){
  clearTimeout(btn._sh);
  btn.textContent = t0; btn.disabled = false;
}
function openPaste(mode){
  srMode = mode;
  var p = document.getElementById('srpaste');
  p.classList.remove('hidden');
  document.getElementById('sr_paste_tip').textContent = (mode === 'url')
    ? '粘贴音源链接（http/https），点「导入」自动下载并识别：'
    : '粘贴音源 JSON 配置或自定义源脚本内容：';
  var ta = document.getElementById('sr_ta');
  ta.value = ''; ta.focus();
}
function submitPaste(){
  var v = (document.getElementById('sr_ta').value || '').trim();
  if (!v) return;
  var btn = document.getElementById('sr_ta_ok');
  var t0 = btn.textContent;
  btn.textContent = '导入中…'; btn.disabled = true;
  slowHint(btn);
  var oneLine = v.indexOf('\n') < 0 && /^https?:\/\//i.test(v);
  var pr = oneLine
    ? get('/api/source/import/url?u=' + encodeURIComponent(v))
    : fetch('/api/source/import/text', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({text: v})
      }).then(function(r){ return r.json(); });
  pr.then(function(j){
    clearSlowHint(btn, t0);
    finishSrcImport(j);
  }).catch(function(){
    clearSlowHint(btn, t0);
    showTip('导入失败：网络或接口异常');
  });
}
function srcImportPick(btn){
  var t0 = btn.textContent;
  btn.textContent = '选择中…'; btn.disabled = true;
  slowHint(btn);
  get('/api/source/import/pick').then(function(j){
    clearSlowHint(btn, t0);
    if (j.cancel) return;
    if (!j.ok && (j.errs || []).length){
      showTip((j.errs || [])[0]);
      return;
    }
    finishSrcImport(j);
  }).catch(function(){
    clearSlowHint(btn, t0);
    showTip('导入失败');
  });
}
function finishSrcImport(j){
  var p = document.getElementById('srpaste');
  if (p) p.classList.add('hidden');
  if (!j || !j.ok){
    showTip((j && j.err) || '没能识别出音源配置');
    return;
  }
  var n = (j.added || []).length, m = (j.updated || []).length;
  var ns = (j.need_setup || []).length;
  showTip('已导入 ' + n + ' 个音源' + (m ? '，更新 ' + m + ' 个' : '')
    + (ns ? '；' + ns + ' 个由脚本提取，需补全参数后启用' : '')
    + (j.mirror ? '（原地址不通，已走镜像下载）' : ''));
  initSources();
}

// ---------------- 已配音源管理 ----------------
// build203：音源确认条显隐策略——集中一处，不散进各事件里（用户「不能做死，留余地」）。
//   dirty  默认：只在改选圆点（未保存）后出现，点「确定」或「取消」即收起
//   always 旧行为：常显「当前使用 + 确定」
//   dialog 预留：以后要改成弹窗，接这个分支即可，不用动别处
// localStorage['yl_src_save_mode'] 可覆盖，方便以后接设置页。
var SRC_SAVE_MODE = (function(){
  try {
    var v = localStorage.getItem('yl_src_save_mode');
    if (v === 'dirty' || v === 'always') return v;
  } catch(e){}
  return 'dirty';
})();

function srcSaveBar(on, name, pending){
  var bar = document.getElementById('srcsave');
  if (!bar) return;
  var show = (SRC_SAVE_MODE === 'always') ? true : !!on;
  bar.classList.toggle('hidden', !show);
  bar.classList.toggle('pending', !!pending && SRC_SAVE_MODE !== 'always');
  var tt = bar.querySelector('.tt');
  if (tt) tt.textContent = (pending && SRC_SAVE_MODE !== 'always') ? '切换为' : '当前使用';
  if (name != null){
    var nn = document.getElementById('srcur_n');
    if (nn) nn.innerHTML = name;
  }
}

function renderSources(){
  get('/api/source/list').then(function(r){
    var list = r.result || [];
    var box = document.getElementById('srmgr');
    var st = document.getElementById('sr_stat');
    if (!box) return;
    if (!list.length){
      box.innerHTML = '';
      if (st) st.textContent = '未配置音源';
      srcSaveBar(false, '', false);
      return;
    }
    if (st) st.textContent = '共 ' + list.length + ' 个音源';
    // 取链平台候选：标准平台 + 已装载脚本声明的平台（脚本可能声明任意 key）
    var plats = [''];
    list.forEach(function(x){
      (x.platforms || []).forEach(function(p){ if (plats.indexOf(p) < 0) plats.push(p); });
    });
    ['kw', 'kg', 'tx', 'mg', 'wy'].forEach(function(p){
      if (plats.indexOf(p) < 0) plats.push(p);
    });
    list.forEach(function(x){
      if (x.platform && plats.indexOf(x.platform) < 0) plats.push(x.platform);
    });
    box.innerHTML = list.map(function(s){
      var isScript = s.kind === 'script';
      var PMAP = { wy:'聚合搜索', kg:'聚合搜索·扩展', fs:'云音乐·音效素材' };
      var takes = [];
      if (isScript && s.enabled){
        (s.platforms || []).forEach(function(p){
          if (PMAP[p]) takes.push(srcLabel(PMAP[p]));
        });
      }
      var meta = isScript
        ? '脚本音源'
          + (s.platforms && s.platforms.length
             ? '<span class="plat">'+esc(s.platforms.map(srcLabel).join(' / '))+'</span>' : '')
          + (s.actions && s.actions.length
             ? '<span class="plat">'+esc(s.actions.join(' / '))+'</span>' : '')
          + (s.mounted && (s.actions || []).indexOf('musicSearch') < 0
             ? '<span class="plat warn" title="官方契约里自定义源只负责取直链，搜歌由播放器内置源完成">仅取链</span>' : '')
          + (takes.length
             ? '<span class="plat on" title="搜索到的歌，播放时取链交给这个音源">接管 ' + esc(takes.join('、')) + '</span>'
             : '')
        : esc(s.base || '（无接口地址）')
          + (s.platform
              ? '<span class="plat">曲库 '+esc(srcLabel(s.platform))+'</span>'
                + (s.bridge
                    ? '<span class="plat">取链 → '+esc(s.bridge)+'</span>'
                    : '<span class="plat warn">取链：没有可用的脚本音源</span>')
              : '');
      var stt = isScript
        ? (s.mounted ? (s.enabled ? '<span class="st on">已装载</span>'
                                  : '<span class="st">已停用</span>')
                     : '<span class="st warn">装载失败</span>')
        : (s.ready ? (s.enabled ? '<span class="st on">已启用</span>'
                                : '<span class="st">已停用</span>')
                   : '<span class="st warn">待补全</span>');
      return '<div class="srow'+(s.preferred ? ' cur' : '')+'" data-id="'+esc(s.id)+'"'
        + ' data-nm="'+esc(s.name)+'">'
        + '<input type="radio" class="rd" name="srcur" data-id="'+esc(s.id)+'"'
        + (s.preferred ? ' checked' : '')
        + ' title="选为「当前使用」的音源（只有一个）">'
        + '<input type="checkbox" class="ck"'+(s.enabled ? ' checked' : '')
        + ' title="勾选 = 加入备用池；主源失败或死链时按此顺序自动接替">'
        + '<span class="nm">'+esc(s.name)+'</span>'
        + (s.preferred ? '<span class="curnote">当前使用</span>' : '')
        + '<span class="bs">'+meta+'</span>'
        + stt
        + (isScript ? ''
             : '<select class="bsel" title="这首歌属于哪个平台，决定交给哪个脚本音源取直链">'
               + plats.map(function(p){
                   return '<option value="'+p+'"'+(s.platform === p ? ' selected' : '')+'>'
                     + (p ? '取链 '+p : '取链：不设置') + '</option>';
                 }).join('') + '</select>')
        + (isScript && !s.mounted
             ? '<button class="btn mt" title="'+esc(s.mount_err||'')+'">重装载</button>' : '')
        + '<button class="btn pb" title="检查这个音源现在能不能用、还缺什么">自检</button>'
        + '<button class="btn tg">'+(s.enabled ? '停用' : '启用')+'</button>'
        + '<button class="btn rm">删除</button></div>';
    }).join('');
    // build203：「当前使用」由列表行的小标签显示；确认条默认收起，
    // 只有改选圆点（未保存）才由 srcSaveBar(true, ...) 展开。
    var prefSrc = null;
    list.forEach(function(x){ if (x.preferred) prefSrc = x; });
    box.dataset.pref = prefSrc ? prefSrc.id : '';
    srcSaveBar(false,
               prefSrc ? ('<b>' + esc(prefSrc.name) + '</b>')
                       : '自动（按启用顺序依次尝试）',
               false);
    Array.prototype.forEach.call(box.querySelectorAll('.srow'), function(row){
      var id = row.dataset.id;
      // build193：圆点 = 当前使用（唯一），只改本地选中，点底部「确定」才写配置
      // build203：改选后确认条才出现，带「确定 / 取消」
      var rd = row.querySelector('.rd');
      if (rd) rd.onchange = function(){
        Array.prototype.forEach.call(box.querySelectorAll('.srow'), function(r){
          r.classList.remove('cur');
        });
        row.classList.add('cur');
        srcSaveBar(true, '待保存：<b>' + esc(row.dataset.nm || '') + '</b>', true);
      };
      // build187：勾选框 = 加入备用池（能不能被取链用到）
      var ck = row.querySelector('.ck');
      if (ck) ck.onchange = function(){
        var on = this.checked;
        var self = this;
        get('/api/source/enable?id=' + encodeURIComponent(id)
            + '&on=' + (on ? 1 : 0)).then(function(j){
          if (j && !j.ok){ showTip('该音源还缺参数，补全后再启用'); self.checked = !on; return; }
          initSources();
        }).catch(function(){ self.checked = !on; showTip('操作失败，请重试'); });
      };
      row.querySelector('.tg').onclick = function(){
        var on = this.textContent === '启用';
        get('/api/source/enable?id=' + encodeURIComponent(id)
            + '&on=' + (on ? 1 : 0)).then(function(j){
          if (j && !j.ok){ showTip('该音源还缺参数，补全后再启用'); }
          initSources();
        });
      };
      var bs = row.querySelector('.bsel');
      if (bs) bs.onchange = function(){
        var v = this.value;
        get('/api/source/platform?id=' + encodeURIComponent(id)
            + '&plat=' + encodeURIComponent(v)).then(function(j){
          if (j && !j.ok){ showTip(j.err || '设置失败'); return; }
          showTip(v ? ('取链平台已设为 ' + v
                       + (j.bridge ? '，由「' + j.bridge + '」取直链'
                                   : '，暂无可用的脚本音源'))
                    : '已取消取链平台');
          initSources();
        });
      };
      var pb = row.querySelector('.pb');
      if (pb) pb.onclick = function(){
        pb.textContent = '检查中…'; pb.disabled = true;
        var old = row.nextElementSibling;
        if (old && old.className === 'sprobe') old.remove();
        get('/api/source/probe?id=' + encodeURIComponent(id)).then(function(j){
          pb.textContent = '自检'; pb.disabled = false;
          var c = document.createElement('div');
          c.className = 'sprobe' + ((j && j.ok) ? '' : ' bad');
          c.textContent = (j && (j.text || j.err)) || '自检没有返回结果';
          row.parentNode.insertBefore(c, row.nextSibling);
        }).catch(function(){
          pb.textContent = '自检'; pb.disabled = false;
          showTip('自检请求失败');
        });
      };
      var mb = row.querySelector('.mt');
      if (mb) mb.onclick = function(){
        mb.textContent = '装载中…';
        get('/api/source/mount?id=' + encodeURIComponent(id)).then(function(j){
          showTip(j && j.ok ? '已重新装载' : ('装载失败：' + ((j && j.result && j.result.err) || '')));
          initSources();
        });
      };
      row.querySelector('.rm').onclick = function(){
        var b = this;
        if (b.dataset.ask !== '1'){ b.dataset.ask = '1'; b.textContent = '确认删除'; return; }
        get('/api/source/del?id=' + encodeURIComponent(id)).then(function(){
          showTip('已删除音源');
          initSources();
        });
      };
    });
    // build203：取消 = 圆点退回已保存的那一个，确认条收起，不写配置
    var ccb = document.getElementById('srccancel');
    if (ccb) ccb.onclick = function(){
      var pid = box.dataset.pref || '';
      Array.prototype.forEach.call(box.querySelectorAll('.srow'), function(r){
        var radio = r.querySelector('.rd');
        var hit = !!pid && r.dataset.id === pid;
        r.classList.toggle('cur', hit);
        if (radio) radio.checked = hit;
      });
      var cur = null;
      list.forEach(function(x){ if (x.id === pid) cur = x; });
      srcSaveBar(false,
                 cur ? ('<b>' + esc(cur.name) + '</b>')
                     : '自动（按启用顺序依次尝试）',
                 false);
    };
    // 底部「确定」：把圆点选中的音源写成 preferred（''=没选，回自动）
    var okb = document.getElementById('srcok');
    if (okb) okb.onclick = function(){
      var sel = box.querySelector('.srow.cur .rd');
      var pid = sel ? (sel.dataset.id || '') : '';
      okb.disabled = true;
      var t0 = okb.textContent;
      okb.textContent = '保存中';
      get('/api/source/preferred?id=' + encodeURIComponent(pid)).then(function(j){
        okb.disabled = false; okb.textContent = t0 || '确定';
        if (!j || !j.ok){
          showTip('保存失败：' + ((j && j.err) || '未知原因'));
          return;
        }
        showTip(pid ? ('已确定使用：' + (j.name || '已选') + '，之后播放都用它取直链')
                    : '已改为自动：按启用顺序依次尝试');
        // build203：保存成功即收起确认条（renderSources 内也会复位到干净态）
        srcSaveBar(false, '', false);
        renderSources();
        initSources();
      }).catch(function(){
        okb.disabled = false; okb.textContent = t0 || '确定';
        showTip('保存失败，请重试。');
      });
    };
  }).catch(function(){});
}

function doSearch(){
  var box = document.getElementById('srlist');
  if (!box) return;
  var id = document.getElementById('sr_sel').value;
  var q = (document.getElementById('sr_q').value || '').trim();
  if (!q) return;
  // 演示占位音源：不必联网，直接给出明确指引
  var cur = (window._srcache || []).filter(function(x){ return x.id === id; })[0];
  if (window._srIsPh && window._srIsPh(cur)){
    box.innerHTML = '<div class="msg warn">「' + esc(cur.name)
      + '」是演示占位音源（接口地址 ' + esc(cur.base || '') + ' 是假域名），搜不出真实歌曲。\n\n'
      + '可以这样用：\n· 到「音源管理」把它替换成你的真实接口（按配置注释填 base + search + url + map）；\n'
      + '· 或到「发现 / 排行榜」直接搜曲库、到「本地音乐」导入你自己的音频。</div>';
    return;
  }
  box.innerHTML = '<div class="msg">搜索中…</div>';
  get('/api/source/search?id=' + encodeURIComponent(id)
      + '&q=' + encodeURIComponent(q) + '&limit=20').then(function(r){
    if (!r.ok){ box.innerHTML = '<div class="msg warn">'+esc(r.err || '搜索失败')+'</div>'; return; }
    var items = r.list || [];
    if (!items.length){ box.innerHTML = '<div class="msg">没有找到「'+esc(q)+'」</div>'; return; }
    box.innerHTML = '';
    items.forEach(function(s, i){ box.appendChild(srRow(s, i)); });
  }).catch(function(){ box.innerHTML = '<div class="msg">搜索失败</div>'; });
}

function srRow(s, i){
  var d = document.createElement('div');
  d.className = 'row';
  d.dataset.id = s.source + ':' + s.id; d.dataset.cn = s.name;
  if (state.cur && d.dataset.id === state.cur) d.classList.add('playing');
  d.dataset.cs = s.singer; d.dataset.dln = s.name;
  d.dataset.dlsrc = 'agg';            // 聚合音乐：独立额度
  d.innerHTML =
      '<span class="idx">'+(i+1)+'</span>'
    + (s.pic ? '<img src="'+esc(s.pic)+'" loading="lazy" onerror="this.outerHTML=&quot;<span class=ph>♪</span>&quot;">'
             : '<span class="ph">♪</span>')
    + '<span class="meta"><div class="t">'+esc(s.name)+'</div>'
    + '<div class="s">'+esc(srcLabel(s.srcName || s.source))+'</div></span>'
    + '<span class="col art">'+esc(s.singer || '未知歌手')+'</span>'
    + '<span class="col dur">'+(s.duration ? fmtTime(s.duration) : '—')+'</span>'
    + '<span class="ops">'
    + '<button class="btn play">试听</button>'
    + '<button class="btn dl">下载</button>'
    + '<button class="btn fav">收藏</button></span>';
  d.querySelector('.play').onclick = function(){ srPlay(d, s); };
  d.querySelector('.dl').onclick = function(){ srDownload(d, s); };
  d.querySelector('.fav').onclick = function(){
    var b = this; b.textContent = '…';
    libFav({ plat: s.source, sid: s.id, name: s.name, singer: s.singer,
             album: s.album, pic: s.pic, duration: s.duration }, b);
    b.className = 'btn fav done';
  };
  return d;
}

function srUrl(s){
  return get('/api/source/url?id=' + encodeURIComponent(s.source)
             + '&sid=' + encodeURIComponent(s.id));
}
function srPlay(d, s){
  if (d.dataset.pv){ playRow(d); return; }
  srUrl(s).then(function(u){
    if (!u.ok) return;
    d.dataset.pv = u.url; d.dataset.dlu = u.url; playRow(d);
  });
}
function srDownload(d, s){
  var b = d.querySelector('.dl');
  if (!b || b.dataset.busy === '1') return;
  b.dataset.busy = '1'; b.disabled = true; b.textContent = '取链…';
  srUrl(s).then(function(u){
    if (!u.ok){ b.textContent = u.err ? '无直链' : '取链失败'; b.disabled = false; b.dataset.busy = '0'; return; }
    // 下载与播放共用同一条直链，避免「下载 A、播放 B」
    d.dataset.dlu = u.url; d.dataset.pv = u.url; d.dataset.dln = s.name;
    b.dataset.busy = '0'; b.disabled = false; b.textContent = '下载';
    startDownload(d);
  }).catch(function(){ b.textContent = '取链失败'; b.disabled = false; b.dataset.busy = '0'; });
}

// 下载完成后记进「我的 · 我下载的」
// 2026-11-04 修：必须把后端实际保存的 path 一起记下来，否则「我下载的」
// 里没有本地文件信息，点播放会重新去网络取链 → 播的和下载的不是同一份。
function recordDownload(row, path){
  if (!row) return Promise.resolve();
  var id = row.dataset.id || '';
  var parts = id.split(':');
  var plat = parts.length > 1 ? parts[0] : '';
  var sid = parts.length > 1 ? parts.slice(1).join(':') : id;
  if (!sid) return Promise.resolve();
  var im = row.querySelector('img');
  return libPost('dl_add', { song: {
    id: (plat ? plat + ':' : '') + sid, plat: plat, sid: sid,
    name: row.dataset.cn || '', singer: row.dataset.cs || '',
    pic: (im && im.src) || ''
  }, path: path || '' }).catch(function(){});
}

// ================= 下载（后端直取 + 进度） =================
// ================= 智能下载判断 =================
// 下载前先问后端：这首歌下过没有、下了几份、文件还在不在。
// 判断依据全部来自真实磁盘与下载记录，前端只负责把选择呈现给用户。
function askSmart(title, desc, buttons){
  return new Promise(function(resolve){
    var ov = document.createElement('div');
    ov.style.cssText = 'position:fixed;left:0;top:0;right:0;bottom:0;z-index:99999;'
      + 'background:rgba(6,18,26,.55);display:flex;align-items:center;justify-content:center;';
    var box = document.createElement('div');
    box.style.cssText = 'width:400px;max-width:90%;background:#fff;border-radius:14px;'
      + 'padding:20px 22px 16px;box-shadow:0 20px 60px rgba(0,0,0,.35);'
      + 'font:14px/1.6 "Microsoft YaHei",sans-serif;color:#243640;';
    box.innerHTML = '<div style="font-size:16px;font-weight:700;margin-bottom:8px;color:#12333f">'
      + esc(title) + '</div>'
      + '<div style="font-size:13px;color:#5b6e78;white-space:pre-line;margin-bottom:16px">'
      + esc(desc) + '</div>'
      + '<div style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap" id="__smbtns"></div>';
    ov.appendChild(box);
    document.body.appendChild(ov);
    var bar = box.querySelector('#__smbtns');
    function done(v){ if (ov.parentNode) ov.parentNode.removeChild(ov); resolve(v); }
    buttons.forEach(function(b){
      var el = document.createElement('button');
      el.textContent = b.label;
      el.style.cssText = 'padding:7px 14px;border-radius:8px;border:1px solid #d4e0e5;'
        + 'cursor:pointer;font-size:13px;'
        + (b.primary ? 'background:#1a8fa8;color:#fff;border-color:#1a8fa8;font-weight:600;'
                     : 'background:#f4f8fa;color:#3c5b67;');
      el.onclick = function(){ done(b.value); };
      bar.appendChild(el);
    });
    ov.onclick = function(e){ if (e.target === ov) done('cancel'); };
  });
}

function startDownload(row){
  var btn = row.querySelector('.dl');
  if (!btn || btn.dataset.busy === '1') return;
  var url = row.dataset.dlu || '';
  if (!url){
    btn.textContent = '无下载地址'; btn.disabled = true;
    showTip('这首没有下载直链（音源未提供可用地址），可先试听或换一首');
    return;
  }
  var id = row.dataset.id || '';
  var name = row.dataset.dln || row.dataset.cn || 'track';
  btn.dataset.busy = '1'; btn.disabled = true; btn.textContent = '检查…';

  function reset(text){
    btn.dataset.busy = '0'; btn.disabled = false;
    if (text) btn.textContent = text;
  }
  function playLocal(c){
    row.dataset.pv = c.play_url;
    // dlu 保留原始网络直链：之后若再选「重新下载」，仍能用真实下载地址，
    // 不能把播放用的本地 /api/dl/file 当成下载地址发回后端。
    row.dataset.local = '1';
    reset('已下载 ✓');
    playRow(row);
    showTip('正在播放已下载的那一份');
    if (typeof loadMy === 'function') loadMy();
  }
  function redl(){ doDownload(row, btn, url, name, true); }
  function dedup(c){
    btn.textContent = '去重中…';
    libPost('dl_dedup', { id: id, name: name }).then(function(r){
      if (!r || !r.ok){ showTip('去重失败：' + ((r && r.err) || '未知原因')); reset('下载'); return; }
      showTip('只保留《' + (r.kept || '') + '》，移走 ' + (r.removed || 0)
              + ' 份重复文件（可从回收站恢复）');
      playLocal(c);
    }).catch(function(){ showTip('去重失败，稍后再试'); reset('下载'); });
  }

  get('/api/dl/check?id=' + encodeURIComponent(id) + '&n=' + encodeURIComponent(name))
    .then(function(c){
      if (!c || !c.ok){ doDownload(row, btn, url, name, false); return; }
      if (c.state === 'exists'){
        askSmart('这首歌已经下载过了',
          '《' + name + '》\n已保存：' + c.kept + '（' + fmtSize(c.kept_size) + '）\n'
          + '直接播放已下载的那份，还是重新下载一次？',
          [{label:'播放已下载的', value:'play', primary:true},
           {label:'重新下载', value:'redl'},
           {label:'取消', value:'cancel'}]).then(function(a){
             if (a === 'play') playLocal(c);
             else if (a === 'redl') redl();
             else reset('下载');
           });
      } else if (c.state === 'duplicated'){
        var lines = (c.files || []).slice(0, 5).map(function(f){
          return '· ' + f.name + '（' + fmtSize(f.size) + '）';
        }).join('\n');
        askSmart('检测到 ' + c.count + ' 份重复文件',
          '《' + name + '》被下载过多次：\n' + lines
          + '\n建议去重：只保留内容最完整的一份，其余移到回收站（可恢复）。',
          [{label:'智能去重并播放', value:'dedup', primary:true},
           {label:'仍然重新下载', value:'redl'},
           {label:'取消', value:'cancel'}]).then(function(a){
             if (a === 'dedup') dedup(c);
             else if (a === 'redl') redl();
             else reset('下载');
           });
      } else if (c.state === 'missing'){
        askSmart('之前的下载文件已不在',
          '《' + name + '》的本地文件找不到了（可能被移动或删除）。\n要重新下载一份吗？',
          [{label:'重新下载', value:'redl', primary:true},
           {label:'取消', value:'cancel'}]).then(function(a){
             if (a === 'redl') redl(); else reset('下载');
           });
      } else {
        doDownload(row, btn, url, name, false);
      }
    })
    .catch(function(){ doDownload(row, btn, url, name, false); });
}

function doDownload(row, btn, url, name, replace){
  var src = row.dataset.dlsrc || 'cloud';
  get('/api/dl?src=' + src + '&replace=' + (replace ? '1' : '0')
      + '&u=' + encodeURIComponent(url) + '&n=' + encodeURIComponent(name))
    .then(function(j){
      if (!j.ok){
        btn.dataset.busy = '0'; btn.disabled = false;
        if (j.need_login || j.need_vip){
          btn.textContent = '下载失败';
          showTip(j.err || '下载没成功，请稍后重试');
        } else {
          btn.textContent = '无下载地址';
        }
        return;
      }
      var iv = setInterval(function(){
        get('/api/dl/progress?k=' + j.key).then(function(p){
          if (p.state === 'done'){
            clearInterval(iv);
            btn.className = 'btn dl done'; btn.textContent = '已保存 ✓';
            btn.disabled = false; btn.dataset.busy = '0';
            btn.onclick = function(){ fetch('/api/open_dir'); };
            var saved = recordDownload(row, p.path);
            var localUrl = '/api/dl/file?id=' + encodeURIComponent(row.dataset.id || '')
                         + '&n=' + encodeURIComponent(row.dataset.cn || name || '');
            Promise.resolve(saved).catch(function(){}).then(function(){
              // 播放指向刚保存的本地文件；下载按钮仍保留原始直链，
              // 这样再次下载不会把 /api/dl/file 当外部地址去请求。
              row.dataset.pv = localUrl;
              row.dataset.local = '1';
              if (typeof loadMy === 'function') loadMy();
            });
          } else if (p.state === 'error'){
            clearInterval(iv); btn.textContent = '下载失败'; btn.disabled = false;
            btn.dataset.busy = '0';
          } else {
            btn.textContent = '下载 ' + (p.pct || 0) + '%';
          }
        }).catch(function(){});
      }, 400);
    })
    .catch(function(){ btn.textContent = '下载失败'; btn.disabled = false; btn.dataset.busy = '0'; });
}

// ================= 加入「我的」（歌单） =================
function addToCollect(row){
  var btn = row.querySelector('.fav');
  var id = row.dataset.id || '';
  var parts = id.split(':');
  var plat = parts.length > 1 ? parts[0] : '';
  var sid = parts.length > 1 ? parts.slice(1).join(':') : id;
  var im = row.querySelector('img');
  libFav({ plat: plat, sid: sid, name: row.dataset.cn || '',
           singer: row.dataset.cs || '', pic: (im && im.src) || '',
           url: row.dataset.pv || '' }, btn);
  if (btn) btn.className = 'btn fav done';
}

// ================= 播放条 =================
// 2026-11-26：记住「这首歌是从哪个列表点播的」。只记来源，不改播放队列：
// 队列继续按点播瞬间的行快照走，来源只给「回来源」按钮用。
function playSourceBox(row){
  var p = row && row.parentNode, box = null, view = null;
  while (p){
    if (!box && p.id && /^(pl_rows|chart_rows|search_rows|my_box|d_rows|agg_list|srlist)$/.test(p.id)) box = p;
    if (p.classList && p.classList.contains('vw')){ view = p; break; }
    p = p.parentNode;
  }
  return box || view || null;
}
function capturePlaySource(row){
  var box = playSourceBox(row);
  if (!box) return null;
  var id = box.id || '';
  if (id === 'pl_rows' && state.playlistId)
    return {view:'playlist', title:'歌单 · ' + (state.playlistName || '歌单'),
            playlistId:state.playlistId, playlistName:state.playlistName || '',
            plFrom:state.plFrom || 'discover'};
  if (id === 'chart_rows' || id === 'v_chart')
    return {view:'chart', title:'排行榜',
            chartBoard:state.chartBoard
              ? {plat:state.chartBoard.plat, bid:state.chartBoard.bid,
                 title:state.chartBoard.title} : null,
            chartTag:state.chartTag || null, tagMode:!!state.tagMode};
  if (id === 'search_rows' || id === 'v_search')
    return {view:'search', title:'搜索 · ' + (state.gq || ''), gq:state.gq || '',
            gsrc:state.gsrc || 'all', gtype:state.gtype || 'song'};
  if (id === 'my_box' || id === 'v_my') return {view:'my', title:'我的'};
  if (id === 'v_local') return {view:'local', title:'本地音乐'};
  if (id === 'agg_list' || id === 'srlist' || id === 'v_collect')
    return {view:'collect', title:'聚合音乐'};
  if (id === 'source' || id === 'v_source') return {view:'source', title:'音源管理'};
  if (id === 'd_rows' || id === 'v_discover')
    return {view:'discover', title:'发现', dsort:state.dsort || 'def'};
  return null;
}
function markCurrentPlaying(){
  if (!state.cur) return;
  var rows = document.querySelectorAll('.row');
  for (var i = 0; i < rows.length; i++){
    if (rows[i].dataset.id === state.cur){
      rows[i].classList.add('playing');
      state.curEl = rows[i];
      return;
    }
  }
}
function backToPlaySource(){
  var s = state.playSrc, btn = document.getElementById('pback');
  if (!s){ showTip('先用歌单或榜单点一首歌播放，才找得到来源。'); return; }
  if (s.view === 'playlist'){
    if (!s.playlistId){ showTip('这个歌单来源已失效，请到「我的」重新打开。'); return; }
    state.playlistId = s.playlistId;
    state.playlistName = s.playlistName || '歌单';
    state.plFrom = s.plFrom || 'discover';
    setView('playlist');
  } else if (s.view === 'search'){
    if (s.gq){
      $('#gq').value = s.gq;
      state.gq = s.gq; state.curQuery = s.gq;
      state.gsrc = s.gsrc || 'all'; state.gtype = s.gtype || 'song';
      doGSearch();
    } else setView('search');
  } else {
    if (s.view === 'chart' && s.chartBoard) state.chartBoard = s.chartBoard;
    if (s.view === 'chart' && s.chartTag !== null) state.chartTag = s.chartTag;
    if (s.view === 'chart') state.tagMode = !!s.tagMode;
    if (s.view === 'discover' && s.dsort) state.dsort = s.dsort;
    setView(s.view);
  }
  markCurrentPlaying();
  if (btn) btn.classList.add('on');
  showTip('已回到「' + (s.title || VIEW_TITLE[s.view] || '来源') + '」，歌曲继续播放。');
}
var __pback = document.getElementById('pback');
if (__pback) __pback.onclick = backToPlaySource;

function playRow(row, opts){
  var pv = row.dataset.pv;
  if (!pv) return;
  opts = opts || {};
  var src = opts.noSrc ? null : capturePlaySource(row);   // ★ 同时记来源，「回来源」一键跳回原列表
  if (src){
    state.playSrc = src;
    var pb = document.getElementById('pback');
    if (pb){ pb.disabled = false; pb.classList.remove('on'); }
  }
  // build280：恢复播放不锁队列（没有真实列表上下文），也不改「回来源」；
  // 用户之后再点任意一首歌，正常走 capturePlaySource / lockQueue。
  // ★ 点播即锁定队列作用域：之后切视图/点开别的歌单都不串台。
  // build323：自动连播进来的行已经属于锁好的队列，不再按「行所在容器」重锁一次，
  // 否则切过视图后队列会被缩成当前可见的一小截，播完就停。
  if (!opts.noSrc && !opts.inQueue && !(state.queueRows && state.queueRows.indexOf(row) >= 0))
    lockQueue(row);
  state.playSeq++;
  var isSame = (state.cur === row.dataset.id);
  if (isSame && !au.paused){ au.pause(); return; }       // 再点一次 = 暂停
  document.querySelectorAll('.row.playing').forEach(function(x){ x.classList.remove('playing'); });
  state.cur = row.dataset.id; state.curEl = row;
  // 队列身份与队列位置只在「真实点播」时更新；换源走 applySource，不动这里。
  if (!opts.noSrc){
    state.queueCurId = row.dataset.id;
    if (state.queueRows) state.queuePos = state.queueRows.indexOf(row);
  }
  state.pvRetry = 0;
  // build280：恢复上次曲目时跳过写历史，避免每次开窗口都重复记一条。
  if (!opts.noHist) recordHist(row);
  row.classList.add('playing');
  // 自动换源后显示「实际播放的同名版本」，而不是原来那首 VIP 曲
  $('#ptitle').textContent = row.dataset.sName || (row.querySelector('.t') ? row.querySelector('.t').textContent : (row.dataset.cn || ''));
  $('#psub').textContent = row.dataset.sSinger || row.dataset.cs || '';
  var cov = $('#pcov'), im = row.querySelector('img');
  cov.innerHTML = (im && im.src) ? '<img src="'+esc(im.src)+'">' : '♪';
  $('#pp').disabled = false;
  au.src = pv;
  var pr = au.play();
  if (pr && pr.catch) pr.catch(function(){ $('#pp').textContent = '▶'; });
  $('#pp').textContent = '‖';
  // 歌词层开着的时候，切歌要跟着换词
  if (document.getElementById('lrcwrap').classList.contains('on')) loadLrc();
  // build272：悬浮歌词开着时，切歌也要重新拉词（loadLrc 内 lrcPaint 会推）
  if (LR_FLOAT) loadLrc();
}
// ================= 音源切换（落雪式 findMusic：严格匹配同一首歌）=================
// 用户主动点「换源」才跨源找候选；后端按 时长≤5s + 版本词一致 + 歌名/歌手/专辑
// 严格匹配，宁可返回空也不把 DJ/翻唱版塞进来。选中哪个就用哪个源的 mid 取链。
function switchSource(){
  var el = state.curEl;
  if (!el || !state.cur){ showTip('先点一首歌播放，再点「换源」切换音源。'); return; }
  var parts = String(state.cur).split(':'), curPlat = parts.shift(), curSid = parts.join(':');
  var name = el.dataset.cn || '';
  var singer = el.dataset.cs || '';
  var album = el.dataset.album || '';
  var dur = el.dataset.dur || 0;
  if (!name){ showTip('当前歌曲没有歌名，无法查找其它音源。'); return; }
  var btn = document.getElementById('psrc');
  if (btn){ btn.textContent = '查找中'; btn.disabled = true; }
  get('/api/builtin/other_sources?plat=' + encodeURIComponent(curPlat)
      + '&id=' + encodeURIComponent(curSid)
      + '&name=' + encodeURIComponent(name)
      + '&singer=' + encodeURIComponent(singer)
      + '&album=' + encodeURIComponent(album)
      + '&interval=' + encodeURIComponent(dur)).then(function(r){
    if (btn){ btn.textContent = '换源'; btn.disabled = false; }
    var list = (r && r.list) || [];
    if (!list.length){
      showTip((r && r.err) || '没找到这首歌在其它音源的可靠版本；为避免换成 DJ / 翻唱版，宁可不换。');
      return;
    }
    showSourcePicker(name, list);
  }).catch(function(){
    if (btn){ btn.textContent = '换源'; btn.disabled = false; }
    showTip('查找其它音源失败，请检查网络后重试。');
  });
}
function showSourcePicker(name, list){
  var ov = document.createElement('div');
  ov.style.cssText = 'position:fixed;left:0;top:0;right:0;bottom:0;z-index:99999;'
    + 'background:rgba(6,18,26,.55);display:flex;align-items:center;justify-content:center;';
  var box = document.createElement('div');
  box.style.cssText = 'width:480px;max-width:92%;max-height:80%;overflow:auto;background:#fff;'
    + 'border-radius:14px;padding:18px 20px 14px;box-shadow:0 20px 60px rgba(0,0,0,.35);'
    + 'font:13px/1.6 "Microsoft YaHei",sans-serif;color:#243640;';
  box.innerHTML = '<div style="font-size:15px;font-weight:700;color:#12333f;margin-bottom:3px">换音源</div>'
    + '<div style="font-size:12px;color:#7d9a84;margin-bottom:12px">为「'+esc(name)+'」找到 '+list.length+' 个其它音源的同一版本，点一个播放：</div>'
    + '<div id="__srclist"></div>'
    + '<div style="text-align:right;margin-top:12px"><button id="__srcclose" style="padding:6px 16px;border-radius:8px;border:1px solid #d4e0e5;background:#f4f8fa;color:#3c5b67;cursor:pointer">取消</button></div>';
  ov.appendChild(box);
  document.body.appendChild(ov);
  function done(){ if (ov.parentNode) ov.parentNode.removeChild(ov); }
  box.querySelector('#__srcclose').onclick = done;
  ov.onclick = function(e){ if (e.target === ov) done(); };
  var bar = box.querySelector('#__srclist');
  list.forEach(function(c){
    var row = document.createElement('div');
    row.style.cssText = 'display:flex;align-items:center;gap:10px;padding:9px 10px;margin-bottom:6px;'
      + 'border:1px solid #dcebe0;border-radius:9px;cursor:pointer;background:#fbfefd;';
    row.innerHTML = '<span style="flex:none;font-size:11px;color:#2b6f8c;background:#e5f2f5;'
      + 'border-radius:5px;padding:2px 7px">'+esc(srcLabel(c.srcName || c.source))+'</span>'
      + '<span style="flex:1;min-width:0"><b style="display:block;color:#2c4340;white-space:nowrap;'
      + 'overflow:hidden;text-overflow:ellipsis">'+esc(c.name)+'</b>'
      + '<small style="color:#7d9a84">'+esc(c.singer || '')+(c.album ? ' · '+esc(c.album) : '')+'</small></span>'
      + '<span style="flex:none;font-size:11px;color:#7d9a84">'+(c.duration ? fmtTime(c.duration) : '')+'</span>';
    row.onclick = function(){ done(); applySource(c); };
    row.onmouseover = function(){ row.style.background = '#eaf5f0'; };
    row.onmouseout = function(){ row.style.background = '#fbfefd'; };
    bar.appendChild(row);
  });
}
function applySource(c){
  get('/api/builtin/url?plat=' + encodeURIComponent(c.source)
      + '&id=' + encodeURIComponent(c.id) + '&fresh=1').then(function(u){
    if (!u || !u.ok){
      showTip('「'+srcLabel(c.srcName || c.source)+'」这个源也取不到直链：'+((u && u.err) || '未知原因'));
      return;
    }
    if (state.curEl){ state.curEl.dataset.pv = u.url; state.curEl.dataset.dlu = u.url; }
    // 换源后重试要针对新源，别再回到原来取不到的那条链
    state.cur = c.source + ':' + c.id;
    state.pvRetry = 0;
    au.src = u.url;
    var pr = au.play();
    if (pr && pr.catch) pr.catch(function(){});
    $('#psub').textContent = (c.singer ? c.singer + ' · ' : '') + srcLabel(c.srcName || c.source) + '（已换源）';
    showTip('已换到「'+srcLabel(c.srcName || c.source)+'」的同一版本：'+c.name
            + (c.singer ? ' — '+c.singer : ''));
  }).catch(function(){ showTip('切换音源失败，请重试。'); });
}
document.getElementById('psrc').onclick = switchSource;

// 侧栏底部版本号（build275）：显示真实软件版本（如 1.2.4），不再是 md5 指纹。
// 用户反馈指纹串看不懂；指纹仍保留在 title 里供排查「装了新版还是老界面」。
function initVerBadge(){
  get('/api/ver').then(function(r){
    var el = document.getElementById('bver');
    if (!el || !r) return;
    var v = String(r.ver || '').trim();
    el.textContent = v || (r.tag ? String(r.tag).slice(0, 6) : '…');
    el.title = v
      ? ('亚蓝云音乐 v' + v + ' · 页面指纹 ' + (r.tag || ''))
      : ('页面指纹 ' + (r.tag || ''));
  }).catch(function(){});
}
initVerBadge();

$('#pp').onclick = function(){
  if (!au.src) return;
  if (au.paused){ au.play(); $('#pp').textContent = '‖'; }
  else { au.pause(); $('#pp').textContent = '▶'; }
};
au.addEventListener('timeupdate', function(){
  var pct = au.duration ? (au.currentTime / au.duration * 100) : 0;
  document.getElementById('pg').style.width = pct + '%';
  document.getElementById('knob').style.left = pct + '%';
  document.getElementById('cur_t').textContent = fmtTime(au.currentTime);
  var _li = LR.idx;
  lrcSync();
  // 卡拉OK填充要跟着秒走：换行的那次 lrcSync 已推过，其余每次 timeupdate 推进度。
  if (LR_FLOAT && LR.idx === _li) lrcFloatPush(true);
});
au.addEventListener('loadedmetadata', function(){
  document.getElementById('tot_t').textContent = fmtTime(au.duration);
});
au.addEventListener('play', function(){ $('#pp').textContent = '‖'; });
au.addEventListener('pause', function(){ $('#pp').textContent = '▶'; });
// CDN 直链带有效期，缓存里的链接可能已过期：失败一次就换新链重试，还不行才提示
au.addEventListener('error', function(){
  if (!au.src || !state.cur) return;
  // 本地下载文件失效时绝不偷偷换成网络直链，否则又变成「播放的不是下载的那份」
  if (state.curEl && state.curEl.dataset.local === '1'){
    nextAfterUnplayable(state.curEl, '本地文件打不开（可能已被移动或删除），已跳过。', false);
    return;
  }
  if (state.pvRetry >= 1){
    // build188：换新链也放不出来 = 这首确实没得播，踢出列表并顺到下一首
    dropBadAndNext('这首歌放不出来（链接失效或受版权限制），已从列表移除并跳过。');
    return;
  }
  var parts = String(state.cur).split(':'), plat = parts.shift(), sid = parts.join(':');
  if (!plat || !sid) return;
  state.pvRetry = 1;
  // 链接失效重试：先原样重取，失败再严格换源找同款（不换 DJ/翻唱）。
  // fresh=1 跳过缓存；换源兜底在后端，这里带上行上的歌名/歌手/专辑/时长。
  var el = state.curEl;
  var q = '/api/builtin/url_auto_switch?fresh=1&plat=' + encodeURIComponent(plat)
        + '&id=' + encodeURIComponent(sid);
  if (el){
    q += '&name=' + encodeURIComponent(el.dataset.cn || '')
       + '&singer=' + encodeURIComponent(el.dataset.cs || '')
       + '&album=' + encodeURIComponent(el.dataset.album || '')
       + '&interval=' + encodeURIComponent(el.dataset.dur || 0);
  }
  get(q).catch(function(){
    return get('/api/builtin/url?fresh=1&plat=' + encodeURIComponent(plat)
               + '&id=' + encodeURIComponent(sid));
  }).then(function(r){
    if (!r || !r.ok){
      state.pvRetry = 0;
      nextAfterUnplayable(state.curEl, failMsg(r, '这首歌取不到可播链接') + '，已跳过。', true);
      return;
    }
    if (el){ el.dataset.pv = r.url; el.dataset.dlu = r.url; markSwitched(el, r); }
    au.src = r.url;
    var pr = au.play();
    if (pr && pr.catch) pr.catch(function(){});
  }).catch(function(){ state.pvRetry = 0; });
});

// 播放模式：顺序 / 单曲 / 随机
var PMODES = ['list', 'one', 'shuffle'];
var PMODE_TXT = { list:'顺序', one:'单曲', shuffle:'随机' };
document.getElementById('pmode').onclick = function(){
  var i = PMODES.indexOf(state.pmode);
  state.pmode = PMODES[(i + 1) % PMODES.length];
  this.textContent = PMODE_TXT[state.pmode];
  this.classList.toggle('on', state.pmode !== 'list');
  showTip('播放模式：' + PMODE_TXT[state.pmode]
    + (state.pmode === 'one' ? '（当前曲目循环）'
       : state.pmode === 'shuffle' ? '（在当前列表中随机）' : '（播完自动下一首）'));
};

// 队列 = 点播那一刻所在列表的全部可播行快照（不只算已经取过链的行）。
// ★ 2026-11-21：点第 10 首后要能顺着播到 11、12…，所以未取链的行也算队列成员，
//   轮到它时再按行上挂的歌曲信息实时取链。
// ★ 2026-11-24：以前取「当前可见视图的行」——用户正在听收藏列表，中途去点开
//   一个在线歌单，视图一变，播完自动下一首就串进那个歌单（还把两个列表混着放）。
//   改成点播时锁定快照：切视图/翻页/点开别的歌单都不动队列，只有再次点播才重锁。
function rowsInScope(vw){
  if (!vw) return [];
  return Array.prototype.slice.call(vw.querySelectorAll('.row'))
    .filter(function(r){
      if (r.dataset.pv) return true;
      var b = r.querySelector('.play');
      return b && !b.disabled && !b.classList.contains('warnbtn')
             && !r.classList.contains('gone');
    });
}
function rowScope(row){
  // 行所在的内容容器：优先最近的 .rows-box / #my_box 等，退回所在视图。
  var p = row && row.parentNode;
  while (p){
    if (p.classList && (p.classList.contains('rows-box')
        || p.id === 'my_box' || p.classList.contains('vw'))) return p;
    p = p.parentNode;
  }
  return document.querySelector('.vw:not(.hidden)');
}
function lockQueue(row){
  var rows = rowsInScope(rowScope(row));
  state.queueRows = rows;
  // build323：队列身份 = 点播这一刻的曲目 id 序列，脱离 DOM 也不丢。
  state.queueIds = rows.map(function(r){ return r && r.dataset.id || ''; });
  state.queuePos = rows.indexOf(row);
  state.queueCurId = row && row.dataset.id || null;
}
function visibleRows(){
  // build323：以点播瞬间的快照为准，不再用 isConnected 过滤。
  // 列表重绘 / 切视图后旧行虽脱离 DOM，但 dataset.pv 还在，能照常取链续播；
  // 若改成回退到「当前可见视图」，就会串到别的歌单或从第一首重来。
  if (state.queueRows && state.queueRows.length) return state.queueRows;
  return rowsInScope(document.querySelector('.vw:not(.hidden)'));
}
// build323：队列里按 id 找行。列表重绘后旧节点仍在快照里，但用户可能已回到
// 新列表；先按 id 在当前 DOM 找新行（顺序仍用 queueIds），找不到再用快照行。
function rowByIdInQueue(id){
  if (!id) return null;
  var rows = document.querySelectorAll('.row');
  for (var i = 0; i < rows.length; i++){
    if (rows[i].dataset.id === id) return rows[i];
  }
  if (state.queueRows){
    for (var j = 0; j < state.queueRows.length; j++){
      if (state.queueRows[j] && state.queueRows[j].dataset.id === id)
        return state.queueRows[j];
    }
  }
  return null;
}
function playQueueRow(row){
  if (!row) return;
  if (row.dataset.pv){ playRow(row); return; }
  var b = row.querySelector('.play');
  if (b && !b.disabled && !b.classList.contains('warnbtn')) b.click();
}
// build188：确认播不出来的歌 → 记黑名单 + 从列表移除，返回它原来的位置
function dropBadRow(el){
  if (!el) return -1;
  var rows = visibleRows();
  var i = rows.indexOf(el);
  markBadTrack(el.dataset.id);
  // build323：快照里也摘掉，否则播完烂歌后又从快照里把它翻出来。
  if (state.queueRows && i >= 0 && state.queueRows === rows) state.queueRows.splice(i, 1);
  if (state.queueIds && i >= 0) state.queueIds.splice(i, 1);
  if (state.queuePos > i) state.queuePos--;
  if (el.parentNode) el.parentNode.removeChild(el);
  return i;
}
function dropBadAndNext(msg){
  var i = dropBadRow(state.curEl);
  state.curEl = null;
  if (msg) showTip(msg);
  var rest = visibleRows();
  if (!rest.length) return;                    // 提示已经说过，不再刷第二条
  playQueueRow(rest[i >= 0 ? Math.min(i, rest.length - 1) : 0]);
}
// build324：这首没直链/链接失效时，接着播队列里剩下的歌，不把队列晾在原地。
// remove=true 只摘确实不可播的普通行；榜单行和软失败保留原行，仅跳过，还能重试。
function nextAfterUnplayable(row, msg, remove){
  if (msg) showTip(msg);
  var rows = visibleRows();
  if (!rows.length) return;
  var badId = (row && row.dataset.id) || '';
  var at = rowIndexById(rows, badId || state.queueCurId);
  if (at < 0) at = rows.indexOf(row);
  if (at < 0 && state.queuePos >= 0 && state.queuePos < rows.length) at = state.queuePos;
  if (remove){
    dropBadRow(row);
    rows = visibleRows();
    if (!rows.length) return;
    at = Math.max(0, Math.min(at, rows.length - 1));
  }
  for (var k = remove ? 0 : 1; k < rows.length; k++){
    var raw = rows[(at + k) % rows.length];
    if (!raw || raw === row || (badId && raw.dataset.id === badId)) continue;
    var nx = (raw.dataset.pv) ? raw : (rowByIdInQueue(raw.dataset.id) || raw);
    if (nx){ playQueueRow(nx); return; }
  }
}
// 2026-11-21：序号/封面/歌名/时长——卡片内任意空白处点一下就播放。
// 只排除按钮/输入框区域，避免点「下载 / 收藏 / 移出」误触发播放。
document.addEventListener('click', function(e){
  var t = e.target;
  if (!t || !t.closest) return;
  if (t.closest('button, input, select, textarea, a, .ops')) return;
  var row = t.closest('.row');
  if (!row || row.classList.contains('gone')) return;
  var b = row.querySelector('.play');
  if (b && !b.disabled && !b.classList.contains('warnbtn')) b.click();
});
// 2026-11-30：按「歌曲 id」在当前队列里定位当前曲目，不再只认 DOM 对象。
// 根因：收藏列表/歌单重新渲染后 state.curEl 指向的旧行已脱离文档，
// rows.indexOf(state.curEl) 返回 -1 → 直接 playQueueRow(rows[0]) = 跳回第一首。
// 现在优先按 id 找（重建后的新行也认），DOM 对象只作次选。
function rowIndexById(rows, id){
  if (!id) return -1;
  for (var m = 0; m < rows.length; m++){
    if (rows[m].dataset.id === id) return m;
  }
  return -1;
}
function playNext(dir){
  var rows = visibleRows();
  if (!rows.length) return;
  if (state.pmode === 'shuffle'){
    var j = Math.floor(Math.random() * rows.length);
    playQueueRow(rows[j]); return;
  }
  // build323：优先用「队列身份」定位。换源会把 state.cur 改成新平台 id，
  // 再用它按 id 找必然落空；队列里存的是点播那一刻的 id，不受换源影响。
  var at = rowIndexById(rows, state.queueCurId || state.cur);
  if (at < 0) at = rowIndexById(rows, state.cur);
  if (at < 0 && state.queuePos >= 0 && state.queuePos < rows.length) at = state.queuePos;
  if (at < 0) at = rows.indexOf(state.curEl);
  if (at < 0){ playQueueRow(rows[0]); return; }
  for (var k = 1; k <= rows.length; k++){
    var raw = rows[(at + dir * k + rows.length * k) % rows.length];
    // 队列行可能已脱离 DOM：按 id 换成本地仍挂着的同名行，保证点击按钮有效。
    // 但快照行已经拿到直链时优先用它，别因为列表重绘又白等一次取链。
    var nx = (raw && raw.dataset.pv) ? raw
           : (rowByIdInQueue(raw && raw.dataset.id) || raw);
    if (nx){ playQueueRow(nx); return; }
  }
}
document.getElementById('pnext').onclick = function(){ playNext(1); };
document.getElementById('pprev').onclick = function(){ playNext(-1); };
au.addEventListener('ended', function(){
  if (state.pmode === 'one'){ au.currentTime = 0; au.play(); return; }
  playNext(1);
});

// ================= 歌词（内置三平台：网易云 / 酷我 / 酷狗）=================
var LR = { lines: [], idx: -1, cache: {}, trans: {} };
var LRC_PLAT_NAME = { wy:'在线曲库', kw:'备选曲库', kg:'扩展曲库' };

// 悬浮歌词卡拉OK：当前行已唱进度 0~1。下一行时间戳是本行终点；
// 末行按字数估一个合理时长，避免最后一句永远填不满。
function lrcProgress(){
  var i = LR.idx, ln = LR.lines[i];
  if (!ln) return 0;
  var t = au.currentTime + 0.2, start = ln.t;
  var nx = LR.lines[i + 1];
  var end = nx ? nx.t : (start + Math.max(2.5, Math.min(8, ln.s.length * 0.32)));
  if (end <= start) return 1;
  return Math.max(0, Math.min(1, (t - start) / (end - start)));
}

// LRC 文本 → [{t: 秒, s: 文本}]，一行多个时间标签会展开成多条
function parseLRC(txt){
  var out = [], re = /\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]/g;
  String(txt || '').split('\n').forEach(function(ln){
    var m, ts = [];
    re.lastIndex = 0;
    while ((m = re.exec(ln))){
      var f = 0;
      if (m[3]) f = (m[3].length === 3 ? +m[3] / 1000 : +m[3] / 100);
      ts.push(+m[1] * 60 + +m[2] + f);
    }
    var s = ln.replace(re, '').trim();
    if (!ts.length || !s) return;
    ts.forEach(function(t){ out.push({ t: t, s: s }); });
  });
  out.sort(function(a, b){ return a.t - b.t; });
  return out;
}

function lrcPaint(r){
  var box = document.getElementById('lrcinner');
  var msg = document.getElementById('lrcmsg');
  LR.lines = []; LR.idx = -1;
  box.innerHTML = '';
  box.style.transform = '';
  var lines = parseLRC(r && r.lyric);
  if (!lines.length){
    msg.classList.remove('hidden');
    msg.textContent = (r && (r.note || r.err)) || '这首没有歌词';
    return;
  }
  msg.classList.add('hidden');
  // 翻译歌词按时间对齐（同一时间戳下挂一行小字）
  var trans = {};
  parseLRC(r.tlyric).forEach(function(x){ trans[x.t.toFixed(2)] = x.s; });
  LR.trans = trans;                    // build272：悬浮歌词也用同一份翻译
  var html = '';
  lines.forEach(function(x, i){
    html += '<div class="lline" data-i="' + i + '">' + esc(x.s) + '</div>';
    var tr = trans[x.t.toFixed(2)];
    if (tr) html += '<div class="lline tr" data-i="' + i + '">' + esc(tr) + '</div>';
  });
  box.innerHTML = html;
  LR.lines = lines;
  lrcSync(true);
}

// 跟随播放进度高亮并滚动（seek 也能正确回退）
function lrcSync(force){
  if (!LR.lines.length) return;
  var box = document.getElementById('lrcinner');
  if (!box) return;
  var t = au.currentTime + 0.2, i = LR.idx < 0 ? 0 : LR.idx;
  if (i > LR.lines.length - 1) i = LR.lines.length - 1;
  while (i + 1 < LR.lines.length && LR.lines[i + 1].t <= t) i++;
  while (i > 0 && LR.lines[i].t > t) i--;
  if (i === LR.idx && !force) return;
  LR.idx = i;
  var olds = box.querySelectorAll('.lline.on');
  for (var k = 0; k < olds.length; k++) olds[k].classList.remove('on');
  var cur = box.querySelectorAll('.lline[data-i="' + i + '"]');
  var top = 0, h = 0;
  for (var j = 0; j < cur.length; j++){
    cur[j].classList.add('on');
    if (!j){ top = cur[j].offsetTop; h = cur[j].offsetHeight; }
  }
  box.style.transform = 'translateY(' + (-(top + h / 2)) + 'px)';
  if (LR_FLOAT) lrcFloatPush(false);    // build272：高亮行变了就推给悬浮窗
}

function loadLrc(){
  var box = document.getElementById('lrcinner');
  var msg = document.getElementById('lrcmsg');
  var by = document.getElementById('lrcby');
  by.textContent = '';
  box.innerHTML = ''; LR.lines = []; LR.idx = -1; box.style.transform = '';
  // build272：切到无歌词曲目时把悬浮窗清空，别残留上一首的词
  if (LR_FLOAT) lrcFloatPush(true);
  if (!state.cur){
    msg.classList.remove('hidden');
    msg.textContent = '还没有播放歌曲';
    return;
  }
  var parts = String(state.cur).split(':');       // dataset.id 形如 「wy:85540」
  var plat = parts.shift(), sid = parts.join(':');
  if (!LRC_PLAT_NAME[plat]){
    msg.classList.remove('hidden');
    msg.textContent = '当前曲目暂无歌词（本地音乐 / 音效素材不提供歌词）';
    return;
  }
  var key = plat + ':' + sid;
  if (LR.cache[key]){ lrcPaint(LR.cache[key]); by.textContent = '· ' + LRC_PLAT_NAME[plat]; return; }
  msg.classList.remove('hidden');
  msg.textContent = '歌词加载中…';
  get('/api/builtin/lyric?plat=' + encodeURIComponent(plat)
      + '&id=' + encodeURIComponent(sid)).then(function(r){
    LR.cache[key] = r;
    var wrap = document.getElementById('lrcwrap');
    // build272：悬浮模式下 lrcwrap 是关的，但歌词仍要拉回来给悬浮窗用
    if ((!wrap.classList.contains('on') && !LR_FLOAT) || state.cur !== key) return;
    lrcPaint(r);
    if (LR_FLOAT) lrcFloatPush(true);   // 首屏/切歌强制推一次，哪怕 idx 没变
    if (r && r.by) by.textContent = '· ' + (LRC_PLAT_NAME[r.by] || r.by);
  }).catch(function(){
    msg.classList.remove('hidden');
    msg.textContent = '歌词加载失败，稍后再试';
    if (LR_FLOAT) lrcFloatPush(true);
  });
}

// ---- build272：歌词展示方式（全屏 / 悬浮）----
// 悬浮窗是主进程独立顶层窗，只从 fs_proxy 的共享状态读歌词；
// 这里每次歌词高亮变化就把「当前行 + 上下文 + 曲目」推过去。
var LR_FLOAT = false;                 // 页面侧「要不要悬浮」的意愿
var LR_PUSH_SEQ = -1;

function lrcFloatPush(force){
  if (!LR_FLOAT) return;
  var i = LR.idx;
  if (!force && i === LR_PUSH_SEQ) return;
  LR_PUSH_SEQ = i;
  var lines = [], prog = lrcProgress();
  for (var j = Math.max(0, i - 2); j <= Math.min(LR.lines.length - 1, i + 2); j++){
    var x = LR.lines[j];
    lines.push({ s:x.s, tr:(LR.trans[x.t.toFixed(2)] || ''),
                 cur:j === i, prog:(j === i ? prog : 0) });
  }
  fetch('/api/lyric/float', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({
      want:true, lines:lines, idx:i,
      title:(document.getElementById('ptitle')||{}).textContent || '',
      sub:(document.getElementById('psub')||{}).textContent || '',
      playing:!!(!au.paused)
    })
  }).catch(function(){});
}

function lrcFloatOff(){
  LR_FLOAT = false;
  LR_PUSH_SEQ = -1;
  fetch('/api/lyric/float', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({ want:false })
  }).catch(function(){});
}

function lrcPickShow(ev){
  var pick = document.getElementById('lrcpick');
  var full = pick.querySelector('[data-mode="full"]');
  var flt = pick.querySelector('[data-mode="float"]');
  var wrap = document.getElementById('lrcwrap');
  full.classList.toggle('cur', wrap.classList.contains('on'));
  flt.classList.toggle('cur', LR_FLOAT);
  var b = document.getElementById('plrc').getBoundingClientRect();
  pick.classList.add('on');
  pick.style.left = Math.max(2, Math.min(b.left, window.innerWidth - pick.offsetWidth - 4)) + 'px';
  pick.style.top = Math.max(2, b.top - pick.offsetHeight - 6) + 'px';
  ev.stopPropagation();
}
function lrcPickHide(){ document.getElementById('lrcpick').classList.remove('on'); }

document.getElementById('plrc').onclick = lrcPickShow;
document.addEventListener('click', function(ev){
  var pick = document.getElementById('lrcpick');
  if (pick.classList.contains('on') && !pick.contains(ev.target)) lrcPickHide();
});
document.getElementById('lrcpick').addEventListener('click', function(ev){
  var it = ev.target.closest ? ev.target.closest('.it') : null;
  if (!it) return;
  var mode = it.getAttribute('data-mode');
  lrcPickHide();
  if (mode === 'full'){
    lrcFloatOff();
    document.getElementById('lrcwrap').classList.add('on');
    loadLrc();
  } else {
    document.getElementById('lrcwrap').classList.remove('on');
    LR_FLOAT = true;
    if (!(LR.lines && LR.lines.length)) loadLrc();
    lrcFloatPush(true);
  }
});
document.getElementById('lrcclose').onclick = function(){
  document.getElementById('lrcwrap').classList.remove('on');
};

// 进度条：点击/拖动 seek
var bar = document.getElementById('bar'), seeking = false;
function seek(ev){
  if (!au.duration) return;
  var r = bar.getBoundingClientRect();
  var pct = Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width));
  au.currentTime = pct * au.duration;
}
bar.addEventListener('mousedown', function(ev){ seeking = true; seek(ev); });
window.addEventListener('mousemove', function(ev){ if (seeking) seek(ev); });
window.addEventListener('mouseup', function(){ seeking = false; });
document.getElementById('vol').oninput = function(){ au.volume = +this.value; };

// ==== build250 音乐页中文右键菜单 START ====
// 入口包只有 qtwebengine_en/de/ko... .qm，没有 zh_CN，QWebEngineView 原生
// 右键菜单固定英文。这里在页面层接管 contextmenu（preventDefault 会压掉
// Chromium 原生菜单），按命中目标给中文项：歌曲行=播放/复制歌名/歌手，
// 链接/图片=打开或复制地址，输入框=剪切/复制/全选，空白=复制选中/全选，
// 末尾固定 返回/前进/刷新。只改 HTML，不动 exe、不动用户数据。
(function(){
  var menu = document.getElementById('ylanCtxMenu');
  if (!menu){
    menu = document.createElement('div');
    menu.id = 'ylanCtxMenu';
    document.body.appendChild(menu);
  }
  menu.className = 'hidden';

  function hide(){ menu.className = 'hidden'; }
  function closestEl(t, sel){
    while (t && t.nodeType !== 1) t = t.parentNode;
    return t && t.closest ? t.closest(sel) : null;
  }
  function copyText(s){
    s = String(s == null ? '' : s);
    var ta = document.createElement('textarea');
    ta.value = s;
    ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0;';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); } catch(e){}
    document.body.removeChild(ta);
    if (typeof showTip === 'function') showTip('已复制到剪贴板');
  }
  function addItem(label, fn){
    var d = document.createElement('div');
    d.className = 'it';
    d.textContent = label;
    d.addEventListener('mousedown', function(e){ e.stopPropagation(); });
    d.addEventListener('click', function(e){
      e.stopPropagation(); hide();
      try { fn && fn(); } catch(err){}
    });
    menu.appendChild(d);
  }
  // build251：在「我的」歌单列就地新建歌单并命名（不依赖旧 plbar/pl_new，
  // 三栏模式下 plbar 可能不在文档里）。命名用现有 inlineInput，落库同 pl_add。
  function ctxNewPlaylist(){
    var list = document.getElementById('mb_list');
    if (!list || typeof inlineInput !== 'function'){
      // build253：plbar 已删，不能再回退 newPlaylist()（会互相递归）。
      if (typeof showTip === 'function') showTip('请先在左侧打开「我的歌单」再新建');
      return;
    }
    var holder = document.createElement('div');
    holder.className = 'mbitem plnew';
    var empty = list.querySelector('.myempty');
    if (empty) empty.parentNode.removeChild(empty);
    list.insertBefore(holder, list.firstChild);
    inlineInput(holder, '我的收藏', function(v){
      if (holder.parentNode) holder.parentNode.removeChild(holder);
      if (v === null || !v){
        if (typeof renderMidbar === 'function') renderMidbar();
        return;
      }
      if (typeof libPost === 'function'){
        libPost('pl_add', { name: v }).then(function(r){
          if (r && r.ok){
            if (typeof state !== 'undefined' && state.my) state.my.pid = r.playlist.id;
            if (typeof showTip === 'function') showTip('已新建「' + v + '」');
            if (typeof loadMy === 'function') loadMy();
            else if (typeof renderMidbar === 'function') renderMidbar();
          } else if (typeof showTip === 'function'){
            showTip((r && r.err) || '新建歌单失败');
          }
        }).catch(function(){
          if (typeof showTip === 'function') showTip('新建歌单失败');
        });
      }
    });
  }
  function sep(){
    var d = document.createElement('div');
    d.className = 'sep';
    menu.appendChild(d);
  }
  // 二级菜单：父项悬停向右拉出；子项点击执行后收起整个菜单
  function addSubmenu(label, items, activeIdx){
    var parent = document.createElement('div');
    parent.className = 'it has-sub';
    parent.textContent = label;
    parent.addEventListener('mousedown', function(e){ e.stopPropagation(); });
    var sub = document.createElement('div');
    sub.className = 'submenu';
    for (var i = 0; i < items.length; i++) (function(it, idx){
      var e = document.createElement('div');
      e.className = 'it' + (idx === activeIdx ? ' on' : '');
      e.textContent = it.label;
      e.addEventListener('mousedown', function(ev){ ev.stopPropagation(); });
      e.addEventListener('click', function(ev){
        ev.stopPropagation(); hide();
        try { it.fn && it.fn(); } catch(err){}
      });
      sub.appendChild(e);
    })(items[i], i);
    parent.appendChild(sub);
    menu.appendChild(parent);
  }

  document.addEventListener('contextmenu', function(ev){
    if (menu.contains(ev.target)){ ev.preventDefault(); return; }
    ev.preventDefault();
    menu.innerHTML = '';
    var row = closestEl(ev.target, '.row');
    var a = closestEl(ev.target, 'a[href]');
    var img = closestEl(ev.target, 'img[src]');
    var input = closestEl(ev.target, 'input,textarea,[contenteditable="true"]');
    // build251：「我的」歌单列右键 → 新建/改名/删除歌单；命中歌单项或列空白都算。
    var mbitem = closestEl(ev.target, '.mbitem');
    var mbarea = closestEl(ev.target, '#mb_list, #mb_new, .mb-head');
    var sel = '';
    try { sel = String(window.getSelection() || ''); } catch(e){}

    if (mbitem && mbitem.dataset.pid){
      var pid = mbitem.dataset.pid;
      var nm = '';
      var nn = mbitem.querySelector('.n');
      if (nn) nm = nn.textContent;
      var pl = null;
      try {
        var d0 = (typeof state !== 'undefined' && state.my && state.my.data) || {};
        var arr = d0.playlists || [];
        for (var pi = 0; pi < arr.length; pi++) if (arr[pi].id === pid) pl = arr[pi];
      } catch(e){}
      (function(name, item){
        addItem('重命名歌单「' + (name || '') + '」', function(){
          var n = item.querySelector('.n');
          if (n && typeof inlineInput === 'function'){
            inlineInput(n, name, function(v){
              if (v === null || !v){ if (typeof renderMidbar==='function') renderMidbar(); return; }
              if (typeof libPost === 'function'){
                libPost('pl_rename', { pid: item.dataset.pid, name: v }).then(function(r){
                  if (r && r.ok){ if (typeof showTip==='function') showTip('已改名为「'+v+'」');
                    if (typeof loadMy==='function') loadMy(); }
                });
              }
            });
          }
        });
      })(nm, mbitem);
      addItem('新建歌单…', ctxNewPlaylist);
      (function(name, id){
        addItem('删除歌单「' + (name || '') + '」', function(){
          if (typeof libPost !== 'function') return;
          libPost('pl_del', { pid: id }).then(function(){
            if (typeof state !== 'undefined' && state.my) state.my.pid = '';
            if (typeof showTip === 'function') showTip('已删除歌单「' + name + '」');
            if (typeof loadMy === 'function') loadMy();
          });
        });
      })(nm, pid);
      sep();
    } else if (mbarea){
      addItem('新建歌单…', ctxNewPlaylist);
      sep();
    }
    if (row){
      var sortActive = state.listSort === 'time' ? 0
                     : (state.listSort === 'type' ? 1 : -1);
      addSubmenu('排序', [
        {label:'按时间', fn: function(){ setListSort('time'); }},
        {label:'按类型', fn: function(){ setListSort('type'); }},
        {label:'恢复默认', fn: function(){ resetListSort(); }}
      ], sortActive);
      sep();
    }
    if (row && typeof playRow === 'function' && (row.dataset.pv || row.dataset.dlu)){
      addItem('播放 / 暂停此歌曲', function(){ playRow(row); });
      addItem('复制歌名', function(){
        copyText(row.dataset.cn || row.dataset.n ||
                 (row.querySelector('.t') ? row.querySelector('.t').textContent : ''));
      });
      if (row.dataset.cs || row.dataset.s){
        addItem('复制歌手', function(){ copyText(row.dataset.cs || row.dataset.s); });
      }
      sep();
    }
    if (a){
      addItem('在新标签打开链接', function(){ window.open(a.href, '_blank'); });
      addItem('复制链接地址', function(){ copyText(a.href); });
      sep();
    } else if (img){
      addItem('复制图片地址', function(){ copyText(img.src); });
      sep();
    }
    if (input){
      addItem('剪切', function(){ try { document.execCommand('cut'); } catch(e){} });
      addItem('复制', function(){ try { document.execCommand('copy'); } catch(e){} });
      addItem('全选', function(){
        try { input.select(); input.setSelectionRange(0, input.value.length); } catch(e){}
      });
    } else if (!(mbitem || mbarea)){
      // 歌单列右键已给歌单项，别再混进「全选/复制选中」这类通用项
      if (sel.trim()) addItem('复制选中文字', function(){ copyText(sel); });
      addItem('全选', function(){ try { document.execCommand('selectAll'); } catch(e){} });
    }
    sep();
    addItem('返回', function(){ history.back(); });
    addItem('前进', function(){ history.forward(); });
    addItem('刷新页面', function(){ location.reload(); });

    menu.classList.remove('hidden');
    // 靠右时给「排序」二级菜单留出向右展开的空间，避免被窗口边缘裁掉
    var x = Math.min(ev.clientX, window.innerWidth - menu.offsetWidth - 148);
    var y = Math.min(ev.clientY, window.innerHeight - menu.offsetHeight - 4);
    menu.style.left = Math.max(2, x) + 'px';
    menu.style.top = Math.max(2, y) + 'px';
  });
  document.addEventListener('mousedown', function(ev){
    if (!menu.contains(ev.target)) hide();
  });
  document.addEventListener('keydown', function(ev){
    if (ev.key === 'Escape' || ev.keyCode === 27) hide();
  });
  window.addEventListener('blur', hide);
  // build253：暴露给「我的歌单」标题栏 ＋ 按钮复用（plbar 已删除）。
  window.ctxNewPlaylist = ctxNewPlaylist;
})();
// ==== build250 音乐页中文右键菜单 END ====

// build280：打开音乐窗自动播放上次曲目。
// 数据来源 = 播放历史最新一条（"我的 → 播放记录"同一份），取 plat/sid 用
// fresh=1 重新取链（历史里存的旧直链会过期，不能直接用）。全程静默：
// 离线 / 无历史 / 取链失败 / 播放被拒，都安静跳过，不弹窗不遮界面。
// 只跑一次，且用户先点了别的歌就放弃，避免网络回包覆盖用户操作。
var __restoreDone = false;
function restoreLastSong(){
  if (__restoreDone) return;
  __restoreDone = true;
  var seqAtStart = state.playSeq;
  // 构造临时行交给 playRow：不写历史、不记「回来源」，只填播放条并出声。
  function doPlay(s, id, pv){
    if (state.playSeq !== seqAtStart) return;
    var tmp = document.createElement('div');
    tmp.className = 'row';
    tmp.dataset.id = id;
    tmp.dataset.pv = pv;
    tmp.dataset.cn = s.name || '';
    tmp.dataset.cs = s.singer || '';
    if (s.pic) tmp.innerHTML = '<img src="' + esc(s.pic) + '">';
    playRow(tmp, { noHist:true, noSrc:true });
  }
  get('/api/lib/all').then(function(r){
    var hist = (r && r.data && r.data.history) || [];
    if (!hist.length || state.playSeq !== seqAtStart) return;
    var s = hist[0] || {};
    var id = String(s.id || '').trim();
    var plat = String(s.plat || '').trim();
    var sid = String(s.sid || '').trim();
    var direct = String(s.url || '').trim();
    // build281：历史最新一条常是本地曲（id 形如 L2、url=/local/file?i=N），
    // 它没有 plat；上一版一律走在线取链，后端返回「不支持的平台」→ 静默跳过，
    // 于是「打开音乐窗没歌播」。本地直链由 fs_proxy 提供、不会过期，直接用，
    // 而且不依赖外网，离线照样能恢复。
    var isLocal = /^L\d+$/.test(id) || /^\/local\/file|^\/api\/dl\/file/.test(direct);
    if (isLocal && direct) return doPlay(s, id, direct);
    // 在线曲需要外网；离线时只有上面那类本地曲能恢复。
    if (offlineMode) return;
    if (plat && sid){
      // 在线直链带时间戳会过期，必须 fresh=1 重新取；取不到就静默跳过，
      // 绝不回退历史里的旧链（过期链会触发 error → 换源/顺下一首，反而打扰）。
      return get('/api/builtin/url?plat=' + encodeURIComponent(plat)
                 + '&id=' + encodeURIComponent(sid) + '&fresh=1').then(function(u){
        if (state.playSeq !== seqAtStart) return;
        if (u && u.ok && u.url) doPlay(s, id || (plat + ':' + sid), u.url);
      });
    }
    // 无平台的外部直链（freesound 等稳定 preview）：直接用，不发取链请求。
    if (direct) return doPlay(s, id || sid, direct);
  }).catch(function(){});
}

// 启动：离线（URL ?offline=1，由 Python 探测外网后注入）→ 本地音乐
//       否则默认发现页（热门精选 + 分类歌单）
var offlineMode = false;
(function(){
  var offline = new URLSearchParams(location.search).get('offline') === '1';
  offlineMode = offline;
  initGlobalLayout();        // 全局排列栏 + 观察器，先于首次 setView 装好
  if (offline){
    showTip('温馨提示：未检测到网络连接，已为你展示本地音乐列表。联网后「发现 / 排行榜」即可获取在线曲库。');
    setView('local');
  } else {
    setView('discover');
  }
  // build287：离线也要恢复上次曲目（本地曲不依赖外网）；但不再「页面一加载就播」
  // ——后台预热音乐窗
  // （_preload_music 只构造不 show）也会加载本页，那样会变成「开软件就自己响」。
  // 改由 Python 侧在用户真实点开音乐窗（showEvent）时调用下面这个入口。
  // restoreLastSong 内部已有 __restoreDone + playSeq 双保险：重复调用不重播、
  // 用户先点了歌也不会被网络回包覆盖。
  window.restoreLastSongOnOpen = restoreLastSong;
  // 拉 UI 配置（三栏/皮肤），拿到后再同步一次当前视图
  loadUiConfig().then(function(){ syncMidbar(); });
})();
