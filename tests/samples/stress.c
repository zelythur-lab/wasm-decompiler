// Stress sample: structs, function pointers, floats, i64, switch, parser.
typedef unsigned int u32;
typedef unsigned long long u64;

struct Point { double x, y; int tag; };
struct Node { int value; int next; };

static int table[64];
static double weights[8] = {0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5};

double point_dist2(const struct Point *a, const struct Point *b) {
    double dx = a->x - b->x;
    double dy = a->y - b->y;
    return dx * dx + dy * dy;
}

int point_classify(const struct Point *p) {
    if (p->x > 0 && p->y > 0) return 1;
    if (p->x < 0 && p->y > 0) return 2;
    if (p->x < 0 && p->y < 0) return 3;
    if (p->x > 0 && p->y < 0) return 4;
    return 0;
}

static int op_add(int a, int b) { return a + b; }
static int op_mul(int a, int b) { return a * b; }
static int op_xor(int a, int b) { return a ^ b; }
typedef int (*binop)(int, int);
static binop ops[3] = {op_add, op_mul, op_xor};

int apply_op(int which, int a, int b) {
    if (which < 0 || which > 2) return -1;
    return ops[which](a, b);
}

u64 mix64(u64 x) {
    x ^= x >> 33;
    x *= 0xff51afd7ed558ccdULL;
    x ^= x >> 33;
    x *= 0xc4ceb9fe1a85ec53ULL;
    x ^= x >> 33;
    return x;
}

int parse_int(const char *s, int *out) {
    int sign = 1, value = 0, digits = 0;
    if (*s == '-') { sign = -1; s++; }
    else if (*s == '+') { s++; }
    while (*s >= '0' && *s <= '9') {
        value = value * 10 + (*s - '0');
        s++; digits++;
    }
    if (digits == 0) return 0;
    *out = sign * value;
    return digits;
}

int count_words(const char *s) {
    int words = 0, in_word = 0;
    for (; *s; s++) {
        if (*s == ' ' || *s == '\t' || *s == '\n') in_word = 0;
        else if (!in_word) { in_word = 1; words++; }
    }
    return words;
}

double weighted_sum(const double *v, int n) {
    double total = 0;
    for (int i = 0; i < n && i < 8; i++) total += v[i] * weights[i];
    return total;
}

float clampf(float x, float lo, float hi) {
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}

int weekday_name_len(int day) {
    switch (day) {
        case 0: return 6;  // Sunday
        case 1: return 6;  // Monday
        case 2: return 7;  // Tuesday
        case 3: return 9;  // Wednesday
        case 4: return 8;  // Thursday
        case 5: return 6;  // Friday
        case 6: return 8;  // Saturday
        default: return -1;
    }
}

int list_sum(const struct Node *nodes, int head) {
    int total = 0, cur = head, guard = 0;
    while (cur >= 0 && guard < 1000) {
        total += nodes[cur].value;
        cur = nodes[cur].next;
        guard++;
    }
    return total;
}

void table_init(int seed) {
    for (int i = 0; i < 64; i++) table[i] = (seed * 31 + i * 17) & 0xff;
}

int table_lookup(int key) {
    int idx = (int)(mix64((u64)(u32)key) & 63);
    for (int probe = 0; probe < 64; probe++) {
        int v = table[(idx + probe) & 63];
        if (v == (key & 0xff)) return (idx + probe) & 63;
    }
    return -1;
}

long long fib64(int n) {
    long long a = 0, b = 1;
    for (int i = 0; i < n; i++) { long long t = a + b; a = b; b = t; }
    return a;
}

int gcd3(int a, int b, int c) {
    while (b) { int t = a % b; a = b; b = t; }
    while (c) { int t = a % c; a = c; c = t; }
    return a;
}

double poly_eval(const double *coef, int n, double x) {
    double result = 0;
    for (int i = n - 1; i >= 0; i--) result = result * x + coef[i];
    return result;
}

int run_all(int seed) {
    table_init(seed);
    struct Point p = {3.0, 4.0, 7};
    struct Point q = {0.0, 0.0, 0};
    int total = point_classify(&p) + apply_op(seed % 3, seed, 5);
    total += (int)point_dist2(&p, &q);
    total += table_lookup(seed);
    total += weekday_name_len(seed % 7);
    return total;
}
