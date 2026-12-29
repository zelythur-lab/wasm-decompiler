typedef unsigned int u32;
static u32 rotr(u32 x, int n) { return (x >> n) | (x << (32 - n)); }
u32 hash_mix(const unsigned char *p, int n) {
    u32 h = 2166136261u;
    for (int i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; h = rotr(h, 5); }
    return h;
}
void bubble_sort(int *a, int n) {
    for (int i = 0; i < n; i++)
        for (int j = 0; j + 1 < n - i; j++)
            if (a[j] > a[j + 1]) { int t = a[j]; a[j] = a[j + 1]; a[j + 1] = t; }
}
int binary_search(const int *a, int n, int key) {
    int lo = 0, hi = n - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (a[mid] == key) return mid;
        if (a[mid] < key) lo = mid + 1; else hi = mid - 1;
    }
    return -1;
}
int str_len(const char *s) { int n = 0; while (s[n]) n++; return n; }
int str_cmp(const char *a, const char *b) {
    while (*a && *a == *b) { a++; b++; }
    return (unsigned char)*a - (unsigned char)*b;
}
void mat_mul(const double *a, const double *b, double *c, int n) {
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            double s = 0;
            for (int k = 0; k < n; k++) s += a[i * n + k] * b[k * n + j];
            c[i * n + j] = s;
        }
}
int count_primes(int n) {
    int count = 0;
    for (int i = 2; i <= n; i++) {
        int prime = 1;
        for (int d = 2; d * d <= i; d++) if (i % d == 0) { prime = 0; break; }
        count += prime;
    }
    return count;
}
long collatz(long n) {
    long steps = 0;
    while (n > 1) { n = (n % 2 == 0) ? n / 2 : 3 * n + 1; steps++; }
    return steps;
}
