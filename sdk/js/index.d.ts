export interface Detection { x: number; y: number; w: number; h: number; score?: number }
export interface Frame<T extends Detection = Detection> { width: number; height: number; objects: T[] }
export function objectFrame<T extends Detection>(width: number, height: number, objects: T[]): Frame<T>;
export function detectFrame<P, T extends Detection>(detector: (pixels: P, width: number, height: number) => T[], pixels: P, width: number, height: number): Frame<T>;
export function cornerDetections(rows: ReadonlyArray<readonly [number, number, number, number, number?]>): Detection[];
export function segmentParcels(pixels: Uint8Array | Uint8ClampedArray, channels?: 3 | 4): Frame & {owners: Uint16Array};
export function poseCounts(review: unknown): Array<{frame: number; seconds: number; count: number; matched?: number; reference?: number}>;
