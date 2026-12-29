#include <wasm_simd128.h>
v128_t add4(v128_t a, v128_t b) { return wasm_i32x4_add(a, b); }
v128_t mulf(v128_t a, v128_t b) { return wasm_f32x4_mul(a, b); }
int extract(v128_t a) { return wasm_i32x4_extract_lane(a, 2); }
v128_t splat(int x) { return wasm_i32x4_splat(x); }
v128_t loadit(const void *p) { return wasm_v128_load(p); }
void storeit(void *p, v128_t v) { wasm_v128_store(p, v); }
v128_t konst(void) { return wasm_i32x4_const(1, 2, 3, 4); }
double (*fp)(double);
double call_fp(double x) { return fp(x) + 1.5; }
