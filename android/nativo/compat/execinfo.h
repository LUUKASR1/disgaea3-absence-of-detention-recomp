/* backtrace() da glibc sobre o unwinder do NDK: a bionic so a tem a partir da API 33. GPL-2.0 ou posterior. */
#ifndef D3_EXECINFO_H
#define D3_EXECINFO_H
#include <unwind.h>
#include <stdint.h>
typedef struct { void **pc; int n, max; } D3Bt;
static _Unwind_Reason_Code d3_bt_step(struct _Unwind_Context *u, void *p) {
	D3Bt *b = (D3Bt *)p; uintptr_t pc = _Unwind_GetIP(u);
	if (pc) { if (b->n >= b->max) return _URC_END_OF_STACK; b->pc[b->n++] = (void *)pc; }
	return _URC_NO_REASON;
}
__attribute__((unused)) static int backtrace(void **pc, int max) { D3Bt b = { pc, 0, max }; _Unwind_Backtrace(d3_bt_step, &b); return b.n; }
#endif
