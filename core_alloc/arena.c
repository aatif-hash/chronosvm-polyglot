#define _POSIX_C_SOURCE 200112L
#include "arena.h"

#include <stdlib.h>
#include <string.h>

static inline size_t align_up(size_t n, size_t align) {
    return (n + (align - 1)) & ~(align - 1);
}

static inline uint32_t handle_index(ChronosHandle h) {
    return (uint32_t)(h & 0xFFFFFFFFULL);
}

static inline uint32_t handle_gen(ChronosHandle h) {
    return (uint32_t)(h >> 32);
}

static inline ChronosHandle make_handle(uint32_t idx, uint32_t gen) {
    return ((uint64_t)gen << 32) | (uint64_t)idx;
}

ChronosArena* chronos_arena_create(size_t capacity_bytes, size_t max_slots) {
    ChronosArena* arena = (ChronosArena*)calloc(1, sizeof(ChronosArena));
    if (!arena) return NULL;

    size_t aligned_cap = align_up(capacity_bytes, CHRONOS_CACHE_LINE);
    if (posix_memalign((void**)&arena->base_ptr, CHRONOS_CACHE_LINE, aligned_cap) != 0) {
        free(arena);
        return NULL;
    }
    memset(arena->base_ptr, 0, aligned_cap);

    arena->capacity_bytes = aligned_cap;
    arena->offset_bytes = 0;
    arena->max_slots = max_slots > 0 ? max_slots : 4096;
    arena->active_slots = 0;
    arena->total_allocations = 0;

    arena->generations = (uint32_t*)calloc(arena->max_slots, sizeof(uint32_t));
    arena->slot_ptrs = (void**)calloc(arena->max_slots, sizeof(void*));
    arena->slot_sizes = (size_t*)calloc(arena->max_slots, sizeof(size_t));

    if (!arena->generations || !arena->slot_ptrs || !arena->slot_sizes) {
        chronos_arena_destroy(arena);
        return NULL;
    }

    for (size_t i = 0; i < arena->max_slots; ++i) {
        arena->generations[i] = 1;
    }
    return arena;
}

void chronos_arena_destroy(ChronosArena* arena) {
    if (!arena) return;
    free(arena->base_ptr);
    free(arena->generations);
    free(arena->slot_ptrs);
    free(arena->slot_sizes);
    free(arena);
}

void chronos_arena_reset(ChronosArena* arena) {
    if (!arena) return;
    arena->offset_bytes = 0;
    arena->active_slots = 0;
    for (size_t i = 0; i < arena->max_slots; ++i) {
        arena->generations[i] += 1;
        arena->slot_ptrs[i] = NULL;
        arena->slot_sizes[i] = 0;
    }
}

ChronosHandle chronos_arena_alloc(ChronosArena* arena, size_t bytes) {
    if (!arena || bytes == 0) return 0;
    size_t aligned_bytes = align_up(bytes, CHRONOS_CACHE_LINE);
    if (arena->offset_bytes + aligned_bytes > arena->capacity_bytes) {
        return 0;
    }

    size_t slot = SIZE_MAX;
    for (size_t i = 1; i < arena->max_slots; ++i) {
        if (arena->slot_ptrs[i] == NULL) {
            slot = i;
            break;
        }
    }
    if (slot == SIZE_MAX) return 0;

    void* ptr = arena->base_ptr + arena->offset_bytes;
    arena->offset_bytes += aligned_bytes;
    arena->slot_ptrs[slot] = ptr;
    arena->slot_sizes[slot] = aligned_bytes;
    arena->active_slots += 1;
    arena->total_allocations += 1;

    return make_handle((uint32_t)slot, arena->generations[slot]);
}

void* chronos_arena_resolve(const ChronosArena* arena, ChronosHandle handle) {
    if (!arena || handle == 0) return NULL;
    uint32_t idx = handle_index(handle);
    uint32_t gen = handle_gen(handle);
    if (idx == 0 || idx >= arena->max_slots) return NULL;
    if (arena->generations[idx] != gen) return NULL;
    return arena->slot_ptrs[idx];
}

int chronos_arena_free(ChronosArena* arena, ChronosHandle handle) {
    if (!arena || handle == 0) return 0;
    uint32_t idx = handle_index(handle);
    uint32_t gen = handle_gen(handle);
    if (idx == 0 || idx >= arena->max_slots) return 0;
    if (arena->generations[idx] != gen || arena->slot_ptrs[idx] == NULL) return 0;

    arena->slot_ptrs[idx] = NULL;
    arena->slot_sizes[idx] = 0;
    arena->generations[idx] += 1;
    if (arena->active_slots > 0) arena->active_slots -= 1;
    return 1;
}
