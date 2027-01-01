#include <stdint.h>
#include <stddef.h>
#include <immintrin.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <string.h>
#define TILE ((size_t)65536*8)
static uint64_t horizontal32(__m256i x) { uint32_t out[8]; _mm256_storeu_si256((__m256i*)out,x);uint64_t s=0;for(int i=0;i<8;i++)s+=out[i];return s; }
__attribute__((noinline)) uint64_t crust_split(const uint32_t *p,size_t n){uint64_t sum=0;size_t base=0;const __m256i mask=_mm256_set1_epi32(65535);while(n-base>=8){size_t stop=base+((n-base<TILE?n-base:TILE)&~(size_t)7);__m256i lo=_mm256_setzero_si256(),hi=lo;for(;base<stop;base+=8){__m256i x=_mm256_loadu_si256((const __m256i*)(p+base));lo=_mm256_add_epi32(lo,_mm256_and_si256(x,mask));hi=_mm256_add_epi32(hi,_mm256_srli_epi32(x,16));}sum+=horizontal32(lo)+(horizontal32(hi)<<16);}for(;base<n;base++)sum+=p[base];return sum;}
__attribute__((noinline)) uint64_t c_widen(const uint32_t *p,size_t n){__m256i a=_mm256_setzero_si256(),b=a;size_t i=0;for(;n-i>=8;i+=8){__m256i v=_mm256_loadu_si256((const __m256i*)(p+i));a=_mm256_add_epi64(a,_mm256_cvtepu32_epi64(_mm256_castsi256_si128(v)));b=_mm256_add_epi64(b,_mm256_cvtepu32_epi64(_mm256_extracti128_si256(v,1)));}uint64_t q[4];_mm256_storeu_si256((__m256i*)q,_mm256_add_epi64(a,b));uint64_t s=q[0]+q[1]+q[2]+q[3];for(;i<n;i++)s+=p[i];return s;}
__attribute__((noinline)) uint64_t c_auto(const uint32_t *p,size_t n){uint64_t s=0;for(size_t i=0;i<n;i++)s+=p[i];return s;}
static uint64_t rng=1729;static uint32_t next(void){rng^=rng<<13;rng^=rng>>7;rng^=rng<<17;return (uint32_t)rng;}
static uint64_t ns(void){struct timespec t;clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t);return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;}
typedef uint64_t (*fn)(const uint32_t*,size_t);static volatile uint64_t sink;
int main(void){size_t max=1<<22;uint32_t *p=malloc(max*sizeof *p);if(!p)return 2;fn f[]={crust_split,c_widen,c_auto};size_t sizes[]={0,1,7,8,9,63,64,65,65535,65536,TILE-1,TILE,TILE+1,max};unsigned cases=0;for(int mode=0;mode<5;mode++){for(size_t i=0;i<max;i++)p[i]=(mode==0?0:mode==1?UINT32_MAX:mode==2?(i&1?UINT32_MAX:0):mode==3?65535:next());for(size_t z=0;z<sizeof sizes/sizeof*sizes;z++){size_t n=sizes[z];uint64_t ref=0;for(size_t i=0;i<n;i++)ref+=(uint64_t)p[i];for(int j=0;j<3;j++)if(f[j](p,n)!=ref)return 3;cases++;}}
for(size_t i=0;i<max;i++){p[i]=next();}printf("cases,%u\n",cases);printf("size,round,algo,cpu_ns,checksum\n");size_t work[]={1024,65536,1048576,max};for(int z=0;z<4;z++){size_t n=work[z], reps=max/n;for(int round=0;round<21;round++){int order[]={0,1,2};for(int j=2;j>0;j--){int k=next()%(j+1);int t=order[j];order[j]=order[k];order[k]=t;}for(int j=0;j<3;j++){int q=order[j];uint64_t t=ns(),s=0;for(size_t k=0;k<reps;k++){asm volatile("":::"memory");s+=f[q](p,n);}uint64_t elapsed=ns()-t;sink=s;printf("%zu,%d,%d,%llu,%llu\n",n,round,q,(unsigned long long)elapsed,(unsigned long long)s);}}}free(p);return 0;}
