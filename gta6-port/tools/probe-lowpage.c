// Probe: can a user-mode process commit a page at a very low address on x64 Windows?
// The title reads [0x10] when a pointer is null; if a zero page can live there, the read
// answers zero instead of faulting, which is what the code around it expects.
#include <windows.h>
#include <stdio.h>

int main(void) {
    // 0x10 is inside the range the loader keeps for itself on x64, so try a few.
    const void *places[] = {
        (const void *)0x10,
        (const void *)0x1000,
        (const void *)0x10000,
    };
    for (size_t i = 0; i < sizeof(places) / sizeof(places[0]); i++) {
        void *p = VirtualAlloc((void *)places[i], 0x1000,
                               MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
        printf("VirtualAlloc(%p) -> %p  (errno %lu)\n", places[i], p, GetLastError());
        if (p) {
            // Can it be written? A zero page must stay zero.
            *(volatile unsigned char *)p = 0;
            *(volatile unsigned char *)((char *)p + 0x10) = 0;
            printf("   wrote at %p ok, byte at +0x10 = %u\n", p,
                   *(volatile unsigned char *)((char *)p + 0x10));
            VirtualFree(p, 0, MEM_RELEASE);
        }
    }
    return 0;
}
