export const CANVAS_INTRINSIC = { width: 980, height: 560 } as const

export type CanvasView = {
  scale: number
  offsetX: number
  offsetY: number
}

export type CanvasMetrics = {
  rect: DOMRect
  scaleX: number
  scaleY: number
}

export function getCanvasMetrics(canvas: HTMLCanvasElement): CanvasMetrics {
  const rect = canvas.getBoundingClientRect()
  const scaleX = canvas.width / rect.width
  const scaleY = canvas.height / rect.height
  return { rect, scaleX, scaleY }
}

export function clientToCanvas(
  clientX: number,
  clientY: number,
  canvas: HTMLCanvasElement,
): { x: number; y: number } {
  const { rect, scaleX, scaleY } = getCanvasMetrics(canvas)
  return {
    x: (clientX - rect.left) * scaleX,
    y: (clientY - rect.top) * scaleY,
  }
}

export function canvasToWorld(
  canvasX: number,
  canvasY: number,
  view: CanvasView,
): { x: number; y: number } {
  return {
    x: (canvasX - view.offsetX) / view.scale,
    y: (canvasY - view.offsetY) / view.scale,
  }
}

export function clientToWorld(
  clientX: number,
  clientY: number,
  canvas: HTMLCanvasElement,
  view: CanvasView,
): { x: number; y: number } {
  const p = clientToCanvas(clientX, clientY, canvas)
  return canvasToWorld(p.x, p.y, view)
}

export function worldToCanvas(
  worldX: number,
  worldY: number,
  view: CanvasView,
): { x: number; y: number } {
  return {
    x: view.offsetX + worldX * view.scale + view.scale / 2,
    y: view.offsetY + worldY * view.scale + view.scale / 2,
  }
}

export function fitWorldToCanvas(
  worldWidth: number,
  worldHeight: number,
  canvasWidth: number,
  canvasHeight: number,
  padding = 24,
): CanvasView {
  const scaleX = (canvasWidth - padding * 2) / Math.max(1, worldWidth)
  const scaleY = (canvasHeight - padding * 2) / Math.max(1, worldHeight)
  const scale = Math.min(20, Math.max(2, Math.min(scaleX, scaleY)))
  const offsetX = (canvasWidth - worldWidth * scale) / 2
  const offsetY = (canvasHeight - worldHeight * scale) / 2
  return { scale, offsetX, offsetY }
}

export function zoomAtCanvasPoint(
  view: CanvasView,
  canvasX: number,
  canvasY: number,
  factor: number,
): CanvasView {
  const worldBefore = canvasToWorld(canvasX, canvasY, view)
  const scale = Math.min(24, Math.max(2, view.scale * factor))
  const offsetX = canvasX - worldBefore.x * scale
  const offsetY = canvasY - worldBefore.y * scale
  return { scale, offsetX, offsetY }
}