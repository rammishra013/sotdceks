import { create } from 'zustand'

interface EquipmentState {
  selectedAssetId: string | null
  selectedDriveEnds: string[]
  setSelectedAsset: (id: string | null) => void
  setSelectedDriveEnds: (ends: string[]) => void
  toggleDriveEnd: (end: string) => void
}

export const useEquipmentStore = create<EquipmentState>((set) => ({
  selectedAssetId: null,
  selectedDriveEnds: [],
  setSelectedAsset: (selectedAssetId) => set({ selectedAssetId }),
  setSelectedDriveEnds: (selectedDriveEnds) => set({ selectedDriveEnds }),
  toggleDriveEnd: (end) =>
    set((s) => ({
      selectedDriveEnds: s.selectedDriveEnds.includes(end)
        ? s.selectedDriveEnds.filter((e) => e !== end)
        : [...s.selectedDriveEnds, end],
    })),
}))
