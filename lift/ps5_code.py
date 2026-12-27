"""Fits the translated game code to the PS5.   ps5_code.py <recomp folder> <spu folder>     (after shrink.py, once)
 1. ppu_recomp.h: guest loads and stores as calls to shared routines (PPU_COMPACT), which keeps the program inside an app's 448 MB of program memory
 2. the pending tail call lives in the guest thread's own register block; a thread-local variable is a function call on the PS5
 3. the busy functions (busy.txt, seen in profiles) and the short ones they call go into hot_NN.cpp with the faster inline accesses
 4. MS_SCALE: a fixed share of the full picture size, through the game's own "off" path
 5. sound modules and nine drawing jobs: plain float maths (SPU_FP_PLAIN, spu_helpers.h)"""
import re,glob,os,sys
S,SPU=(os.path.join(x,'') for x in sys.argv[1:3]); HERE=os.path.dirname(os.path.abspath(__file__)); NF=24
def rd(p): return open(p,encoding='utf-8').read()
def wr(p,t): open(p,'w',encoding='utf-8',newline='\n').write(t)
def one(t,a,c,n=1): assert t.count(a)==n,(a[:70],t.count(a)); return t.replace(a,c)
H=S+'ppu_recomp.h'; t=rd(H)
if 'PPU_COMPACT' in t: sys.exit('already done')

# 1. Written in assembly: clang 18 puts a vzeroupper behind the restores of a preserve_all function, which wipes the caller's vectors.
#    Every translated function runs PPU_MM_SNAP first, so ppu_mmc is filled before any of these is called.
C='''#ifndef PPU_FULL   /* a file of busy functions can ask for the inline accesses */
#define PPU_COMPACT 1
#endif
#ifdef PPU_COMPACT
#define PPU_CC(ret) static __attribute__((naked, noinline, used, preserve_all)) ret
#define PPU_CC_ARGS(cold) :: "i"(&ppu_mmc), "i"(&cold), "i"(&vm_store_coh_notify_cold)
/* r11 = ea - 0x10000 + n; past the span: the slow path */
#define PPU_CC_RANGE(n) "leal -0x10000(%%rdi), %%r11d\\n\\taddq $" #n ", %%r11\\n\\tcmpq 8+%c0(%%rip), %%r11\\n\\tjg 9f\\n\\t"
#define PPU_CC_LINE "pushq %%rax\\n\\tmovl %%edi, %%r11d\\n\\tshrl $7, %%r11d\\n\\tleaq g_spu_coh_lines(%%rip), %%rax\\n\\taddq %%rax, %%r11\\n\\tpopq %%rax\\n\\tcmpb $0, (%%r11)\\n\\t"
#define PPU_CC_LD(n, poll, get, T) \\
    PPU_CC(T) vm_c_read##n(uint64_t a) { __asm__(PPU_CC_RANGE(n/8) poll "movl %%edi, %%r11d\\n\\taddq %c0(%%rip), %%r11\\n\\t" get "\\n\\tret\\n9:\\tjmp %c1" PPU_CC_ARGS(vm_read##n##_cold)); }
#define PPU_CC_ST(n, put, T) \\
    PPU_CC(void) vm_c_write##n(uint64_t a, T v) { __asm__(PPU_CC_RANGE(n/8) PPU_CC_LINE "jne 9f\\n\\t" \\
        "movl %%edi, %%r11d\\n\\taddq %c0(%%rip), %%r11\\n\\t" put "\\n\\t" PPU_CC_LINE "jne 8f\\n\\tret\\n" \\
        "8:\\tpushq %%rsi\\n\\tmovl $" #n "/8, %%esi\\n\\tcallq %c2\\n\\tpopq %%rsi\\n\\tret\\n9:\\tjmp %c1" PPU_CC_ARGS(vm_write##n##_cold)); }
PPU_CC_LD(8,  "", "movzbl (%%r11), %%eax", uint8_t)
PPU_CC_LD(16, "", "movzwl (%%r11), %%eax\\n\\trolw $8, %%ax", uint16_t)
PPU_CC_LD(32, "cmpl %%edi, 16+%c0(%%rip)\\n\\tje 9f\\n\\t", "movbel (%%r11), %%eax", uint32_t)
PPU_CC_LD(64, "", "movbeq (%%r11), %%rax", uint64_t)
PPU_CC_ST(8,  "movb %%sil, (%%r11)", uint8_t)
PPU_CC_ST(16, "movbew %%si, (%%r11)", uint16_t)
PPU_CC_ST(32, "movbel %%esi, (%%r11)", uint32_t)
PPU_CC_ST(64, "movbeq %%rsi, (%%r11)", uint64_t)
static_assert(__builtin_offsetof(ppu_mm_cache, vb) == 0 && __builtin_offsetof(ppu_mm_cache, span) == 8 && __builtin_offsetof(ppu_mm_cache, poll) == 16, "the assembly above");
'''
for n in (8,16,32,64): C+='#define vm_read%d_mm(m, a) vm_c_read%d(a)\n#define vm_write%d_mm(m, a, v) vm_c_write%d(a, v)\n'%(n,n,n,n)
C+='#endif\n'
m=re.search(r'^#define vm_read8\(a\)\s+vm_read8_inl',t,re.M); i=t.rfind('\n#if',0,m.start())+1; t=t[:i]+C+t[i:]
N=(8,16,32,64); on='\n'.join('#undef vm_%s%d_mm'%(k,n) for n in N for k in ('read','write'))+'\n'
off='#ifdef PPU_COMPACT\n'+'\n'.join('#define vm_read%d_mm(m, a) vm_c_read%d(a)\n#define vm_write%d_mm(m, a, v) vm_c_write%d(a, v)'%(n,n,n,n) for n in N)+'\n#endif\n'
wr(S+'ppu_hot_on.h','/* busy lifted functions: inline memory accesses */\n'+on); wr(S+'ppu_hot_off.h','/* the rest: the shared ones again */\n'+on+off)

# 2.
t=one(t,'plain state      */\n} ppu_context;','plain state      */\n    void   (*tramp)(void*); /* the pending tail call (g_trampoline_fn) */\n} ppu_context;\n#define g_trampoline_fn (ctx->tramp)'); wr(H,t)
files=sorted(glob.glob(S+'ppu_recomp_*.cpp')); txt={p:rd(p).replace('extern "C" PPU_THREAD_LOCAL void (*g_trampoline_fn)(void*);\n','/* g_trampoline_fn: ctx->tramp, ppu_recomp.h */\n') for p in files}

# 3.
A='#include "ppu_hot_on.h"\n'; Z='#include "ppu_hot_off.h"\n'; hot=[x for x in rd(os.path.join(HERE,'busy.txt')).split('\n') if x]
sig=re.compile(r'^void (func_[0-9A-F]{8})\(ppu_context\* (?:__restrict )?ctx\) \{$',re.M); body={}; pro=None
for p in files:
    s=txt[p]
    for m in sig.finditer(s): body[m.group(1)]=(p,m.start(),s.index('\n}\n',m.end())+3)
    m=sig.search(s)
    if m and (pro is None or m.start()>len(pro)): pro=s[:m.start()]      # the longest one has all the helpers
get=lambda f:txt[body[f][0]][body[f][1]:body[f][2]]
pick={f for f in hot if f in body}; add=set(); call=re.compile(r'(func_[0-9A-F]{8})\(ctx\)')
for r in range(2):
    for f in list(pick|add):
        for g in set(call.findall(get(f))):
            if g in body and g not in pick and g not in add and get(g).count('\n')<=90: add.add(g)
allf=sorted(pick|add); tot=sum(body[f][2]-body[f][1] for f in allf); out=[[]]; n=0
for f in allf:
    if n>tot/NF: out.append([]); n=0
    out[-1].append(f); n+=body[f][2]-body[f][1]
for i,fs in enumerate(out): wr(S+'hot_%02d.cpp'%i,pro+A+'\n'.join(get(f) for f in fs))
print('busy functions:',len(pick),'and',len(add),'short ones, in',len(out),'files')

# 4.
def size(name,t):        # the function is there twice: with its first instructions and without
    i=t.index('void %s(ppu_context* __restrict ctx) {'%name); j=t.index('\n}\n',i); f=t[i:j]
    f=one(f,'        _r4 = _r27 & _r28;\n','        if (g_ms_scale > 0.0f) goto loc_00437054;\n        _r4 = _r27 & _r28;\n')
    f=one(f,'loc_00437054:\n        _f1 = _f31;\n','loc_00437054:\n        _f1 = g_ms_scale > 0.0f ? (double)g_ms_scale : _f31;\n'); return t[:i]+f+t[j:]
done=0
for p in files:
    s=txt[p]; o=[]; i=0
    for a,e,f in sorted((body[f][1],body[f][2],f) for f in allf if body[f][0]==p): o.append(s[i:a]); o.append('/* %s: hot file */\n'%f); i=e
    o.append(s[i:]); s=''.join(o); m=sig.search(s); k=m.start() if m else len(s); s=s[:k]+Z+s[k:]
    if 'void func_00436BF4(ppu_context* __restrict ctx) {' in s:
        s=size('func_00436BF4',size('func_00436C00',s)); i=s.index('void func_00436BF4(ppu_context* __restrict ctx) {'); s=s[:i]+'extern "C" float g_ms_scale;\n'+s[i:]; done+=1
    wr(p,s)
assert done==1

# 5.
PLAIN='jobmod_0d0c57598923_e39C8 jobmod_68fb1d8b692a_e1600 jobmod_7e98d0e21e99_e0DF0 jobmod_879c21e9ceb9_e83F0 jobmod_95e1145299a3_e2620 jobmod_d55c1580490d_e3EA0 jobmod_d78d63199b24_e4E28 jobmod_f5fc590a4369_eABF8 jobmod_fd9c2ec37440_e36A0 msdsp_filter_ls39800 msdsp_i3dl2_ls37000 msdsp_multi_compressor_td_ls37480 task_multistream_mp3_012BC500'.split()
for d in PLAIN:
    q=SPU+d+'/spu_recomp.c'; s=rd(q)
    if 'SPU_FP_PLAIN' not in s[:200]: wr(q,'#ifdef __PROSPERO__\n#define SPU_FP_PLAIN 1   /* see spu_helpers.h */\n#endif\n'+s)
print('done')
