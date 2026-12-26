// SPDX-License-Identifier: MIT
// Experimental offline HTML subset: fixed positioned solid-color rectangles only.
#include <quickjs.h>
#include <zlib.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define W 320
#define H 200
#define MAX_NODES 64
#define NANO_MAX_INPUT 32768
typedef struct { char id[33]; unsigned x,y,w,h; uint32_t rgb; } Box;
static Box boxes[MAX_NODES]; static unsigned count;
static unsigned char pixels[H][W*3+1];
static double deadline;
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec+t.tv_nsec/1e9; }
static int interrupt(JSContext *rt, void *opaque) { (void)rt; (void)opaque; return now()>deadline; }
static int valid_id(const char *s) { size_t n=strlen(s); if(!n || n>32) return 0; for(size_t i=0;i<n;i++) if(!((s[i]>='a'&&s[i]<='z')||(s[i]>='A'&&s[i]<='Z')||(s[i]>='0'&&s[i]<='9')||s[i]=='_'||s[i]=='-')) return 0; return 1; }
static int color(const char *s, uint32_t *out) {
    if(strlen(s)!=7 || *s!='#') return 0;
    uint32_t c=0;
    for(int i=1;i<7;i++){ unsigned v; char a=s[i]; if(a>='0'&&a<='9')v=a-'0';else if(a>='a'&&a<='f')v=a-'a'+10;else if(a>='A'&&a<='F')v=a-'A'+10;else return 0; c=(c<<4)|v; }
    *out=c;return 1;
}
static Box *lookup(const char *s) { for(unsigned i=0;i<count;i++) if(!strcmp(boxes[i].id,s))return &boxes[i]; return NULL; }
static JSValue set_color(JSContext *ctx, JSValueConst self,int argc,JSValueConst *argv) {
    (void)self; if(argc!=2 || !JS_IsString(argv[0]) || !JS_IsString(argv[1]))return JS_ThrowTypeError(ctx,"expected id and RGB string");
    size_t idlen=0,rgblen=0; const char *id=JS_ToCStringLen(ctx,&idlen,argv[0]),*rgb=JS_ToCStringLen(ctx,&rgblen,argv[1]); Box *b=id&&strlen(id)==idlen?lookup(id):NULL;
    uint32_t c; int ok=b&&rgb&&strlen(rgb)==rgblen&&color(rgb,&c); if(ok)b->rgb=c;
    if(id)JS_FreeCString(ctx,id); if(rgb)JS_FreeCString(ctx,rgb);
    return ok?JS_UNDEFINED:JS_ThrowTypeError(ctx,"unknown element or unsupported color");
}
static int eval(JSContext *c,const char *s,size_t n) { JSValue v=JS_Eval(c,s,n,"offline-fixture",JS_EVAL_TYPE_GLOBAL); int ok=!JS_IsException(v); JS_FreeValue(c,v); return ok; }
static int script(const char *s,size_t n) {
    JSRuntime *r=JS_NewRuntime(); if(!r)return 0;
    JS_SetMemoryLimit(r,8*1024*1024); JS_SetMaxStackSize(r,256*1024); JS_SetInterruptHandler(r,interrupt,NULL);
    JSContext *c=JS_NewContext(r); if(!c){JS_FreeRuntime(r);return 0;}
    JSValue global=JS_GetGlobalObject(c); int ok=JS_SetPropertyStr(c,global,"__setColor",JS_NewCFunction(c,set_color,"setColor",2))>=0; JS_FreeValue(c,global);
    const char *shim="globalThis.document=Object.freeze({getElementById:(id)=>({style:{set backgroundColor(v){__setColor(id,v)}}})});";
    deadline=now()+0.20;
    ok=ok&&eval(c,shim,strlen(shim))&&eval(c,s,n);
    // No timers, modules, filesystem, networking, or async job execution.
    if(JS_IsJobPending(r))ok=0;
    JS_FreeContext(c);JS_FreeRuntime(r);return ok;
}
static int load(char *buf) {
    // Strict line grammar. No ignored tags or external resources.
    char *p=buf; int stage=0;
    while(*p){char *line=p; char *nl=strchr(p,'\n'); if(nl){*nl=0;p=nl+1;}else p+=strlen(p);
        size_t len=strlen(line); if(len&&line[len-1]=='\r')line[len-1]=0;
        if(!*line)continue;
        if(!strcmp(line,"<!doctype html>")){if(stage!=0)return 0;stage=1;continue;}
        if(!strcmp(line,"<body style=\"margin:0;background:#ffffff\">")){if(stage!=1)return 0;stage=2;continue;}
        if(!strcmp(line,"</body>")){if(stage!=2&&stage!=3)return 0;stage=4;continue;}
        if(stage!=2)return 0;
        if(!strncmp(line,"<script>",8)){char *end=strstr(line+8,"</script>"); if(!end||end[9])return 0; *end=0; if(!script(line+8,strlen(line+8)))return 0;stage=3;continue;}
        Box b={0}; char rgb[8]={0}; int consumed=0;
        char x[4]={0},y[4]={0},w[4]={0},h[4]={0};
        if(count==MAX_NODES || sscanf(line,"<div id=\"%32[^\"]\" style=\"position:absolute;left:%3[0-9]px;top:%3[0-9]px;width:%3[0-9]px;height:%3[0-9]px;background-color:%7[^\"]\"></div>%n",b.id,x,y,w,h,rgb,&consumed)!=6 || !consumed || line[consumed] || !valid_id(b.id)||lookup(b.id)||!color(rgb,&b.rgb))return 0;
        b.x=(unsigned)atoi(x); b.y=(unsigned)atoi(y); b.w=(unsigned)atoi(w); b.h=(unsigned)atoi(h);
        if(b.x>=W||b.y>=H||b.w==0||b.h==0||b.w>W-b.x||b.h>H-b.y)return 0;
        boxes[count++]=b;
    }
    return stage==4;
}
static void be32(unsigned char *b,uint32_t n) {b[0]=n>>24;b[1]=n>>16;b[2]=n>>8;b[3]=n;}
static int chunk(FILE*f,const char *type,const unsigned char *bytes,uint32_t n) {unsigned char hdr[8], crc[4];be32(hdr,n);memcpy(hdr+4,type,4); uLong c=crc32(0,(const Bytef*)type,4);if(n)c=crc32(c,bytes,n);be32(crc,(uint32_t)c);return fwrite(hdr,1,8,f)==8&&(!n||fwrite(bytes,1,n,f)==n)&&fwrite(crc,1,4,f)==4;}
static int screenshot(const char *filename) {
    for(unsigned y=0;y<H;y++){pixels[y][0]=0;memset(pixels[y]+1,255,W*3);}
    for(unsigned i=0;i<count;i++){Box b=boxes[i];for(unsigned y=b.y;y<b.y+b.h;y++)for(unsigned x=b.x;x<b.x+b.w;x++){unsigned char *p=pixels[y]+1+3*x;p[0]=b.rgb>>16;p[1]=b.rgb>>8;p[2]=b.rgb;}}
    uLongf n=compressBound(sizeof pixels);unsigned char *compressed=malloc(n);if(!compressed)return 0;
    if(compress2(compressed,&n,(const Bytef*)pixels,sizeof pixels,6)!=Z_OK){free(compressed);return 0;}
    FILE*f=fopen(filename,"wb");if(!f){free(compressed);return 0;}
    unsigned char ihdr[13]={0};be32(ihdr,W);be32(ihdr+4,H);ihdr[8]=8;ihdr[9]=2;
    const unsigned char magic[]={137,80,78,71,13,10,26,10};
    int ok=fwrite(magic,1,8,f)==8&&chunk(f,"IHDR",ihdr,13)&&chunk(f,"IDAT",compressed,(uint32_t)n)&&chunk(f,"IEND",NULL,0);
    if(fclose(f)!=0)ok=0;free(compressed);return ok;
}
int main(int argc,char**argv) {
    if(argc!=3){fprintf(stderr,"usage: nano fixture.html output.png\n");return 2;}
    FILE*f=fopen(argv[1],"rb");if(!f)return 2;
    char buf[NANO_MAX_INPUT+1];size_t n=fread(buf,1,sizeof buf,f);int ok=!ferror(f)&&n<=NANO_MAX_INPUT&&!memchr(buf,0,n);fclose(f);if(!ok)return 2;buf[n]=0;
    if(!load(buf)){fprintf(stderr,"unsupported or invalid fixture\n");return 2;}
    if(!screenshot(argv[2]))return 2;
    printf("{\"width\":%d,\"height\":%d,\"boxes\":[",W,H);
    for(unsigned i=0;i<count;i++){Box b=boxes[i];printf("%s{\"id\":\"%s\",\"x\":%u,\"y\":%u,\"w\":%u,\"h\":%u,\"rgb\":\"#%06x\"}",i?",":"",b.id,b.x,b.y,b.w,b.h,b.rgb);}
    puts("]}");return 0;
}
