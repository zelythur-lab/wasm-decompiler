int counter;
int bump(void) { return __atomic_add_fetch(&counter, 1, __ATOMIC_SEQ_CST); }
int swap(int v) { return __atomic_exchange_n(&counter, v, __ATOMIC_SEQ_CST); }
int cas(int expect, int v) {
    __atomic_compare_exchange_n(&counter, &expect, v, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST);
    return expect;
}
int load_counter(void) { return __atomic_load_n(&counter, __ATOMIC_ACQUIRE); }
