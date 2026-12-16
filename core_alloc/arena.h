#ifndef CHRONOS_ARENA_H
#define CHRONOS_ARENA_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CHRONOS_CACHE_LINE 64

/* Generation-tagged 64-bit fat handle: [32-bit generation | 32-bit slot_index] */
typedef uint64_t ChronosHandle;

typedef struct {
    uint8_t* base_ptr;
    size_t capacity_bytes;
    size_t offset_bytes;
    uint32_t* generations;
    void** slot_ptrs;
    size_t* slot_sizes;
    size_t max_slots;
    size_t active_slots;
    uint64_t total_allocations;
} ChronosArena;

ChronosArena* chronos_arena_create(size_t capacity_bytes, size_t max_slots);
void chronos_arena_destroy(ChronosArena* arena);
void chronos_arena_reset(ChronosArena* arena);

/* Cache-line aligned allocation returning a generation-tagged fat handle */
ChronosHandle chronos_arena_alloc(ChronosArena* arena, size_t bytes);
void* chronos_arena_resolve(const ChronosArena* arena, ChronosHandle handle);
int chronos_arena_free(ChronosArena* arena, ChronosHandle handle);

#ifdef __cplusplus
}
#endif

#endif /* CHRONOS_ARENA_H */
