int fib(int n) {
    int a = 0, b = 1;
    while (n > 0) { int t = a + b; a = b; b = t; n--; }
    return a;
}
int gcd(int a, int b) {
    while (b != 0) { int t = a % b; a = b; b = t; }
    return a;
}
int classify(int x) {
    if (x < 0) return -1;
    if (x == 0) return 0;
    return 1;
}
static const char msg[] = "hello wasm";
const char *greeting(void) { return msg; }
int sum_array(const int *p, int n) {
    int s = 0;
    for (int i = 0; i < n; i++) s += p[i];
    return s;
}
