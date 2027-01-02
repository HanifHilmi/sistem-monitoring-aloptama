import { beforeEach, describe, expect, it } from 'vitest'
import type { TopoEquipment, Topology } from '@/api/types'
import { draftOf } from '@/utils/topology'
import { useTopologyBoard, type TopologyBoard } from './useTopologyBoard'

const equipment = (id: number, in_service = true): TopoEquipment => ({
  id,
  code: `E${id}`,
  name: `Equipment ${id}`,
  place: 'server',
  place_name: 'Server & Client',
  cdp: null,
  in_service,
  parts: 0,
})
const node = (id: string, e: TopoEquipment, x: number) => ({
  id,
  kind: 'equipment' as const,
  name: e.name,
  own_name: e.name,
  icon: 'box' as const,
  x,
  y: 200,
  site: null,
  equipment: e,
  address: null,
  check: null,
})
const drawing = (): Topology => ({
  system: 'X',
  saved: true,
  version: 1,
  areas: [{ id: 'a1', kind: 'area', label: 'Room', left: null, right: null, x: 0, y: 100, w: 500, h: 200 }],
  nodes: [node('n1', equipment(1), 100), node('n2', equipment(2), 400), node('n3', equipment(3, false), 900)],
  links: [{ id: 'l1', a: 'n1', b: 'n2', type: 'cable' }],
  tray: [{ kind: 'equipment', name: 'Equipment 4', icon: 'ups', site: null, equipment: equipment(4) }],
})

let board: TopologyBoard
beforeEach(() => {
  board = useTopologyBoard()
  board.show(drawing())
})
const ids = () => board.state.value.nodes.map((n) => n.id)
const waiting = () => board.state.value.tray.map((w) => w.name)

describe('arranging a topology', () => {
  it('puts a thing from the tray on the grid, chosen, and out of the tray', () => {
    board.add({ from: 'tray', item: board.state.value.tray[0]! }, { x: 203, y: 198 })
    expect(board.node.value).toMatchObject({ x: 200, y: 200, name: 'Equipment 4', kind: 'equipment' })
    expect(waiting()).toEqual([])
    board.undo()
    expect([ids(), waiting()]).toEqual([['n1', 'n2', 'n3'], ['Equipment 4']])
  })
  it('taken out, it goes back to the tray with its lines gone', () => {
    board.removeNode('n1')
    expect(waiting()).toEqual(['Equipment 4', 'Equipment 1'])
    expect(board.state.value.links).toEqual([])
  })
  it('but not while it still stands somewhere else, nor when it is no longer used', () => {
    board.again('n1')
    board.removeNode('n1')
    board.removeNode('n3')
    expect(waiting()).toEqual(['Equipment 4'])
  })
  it('renames every box of one piece of equipment at once, and undoes it at once', () => {
    board.again('n1')
    const names = () => board.state.value.nodes.map((n) => n.name)
    board.rename(board.selected.value!.id, 'Radio 9')
    expect(names()).toEqual(['Radio 9', 'Equipment 2', 'Equipment 3', 'Radio 9'])
    // only what has another name now is sent with one
    expect(draftOf(board.state.value, 1).nodes.map((n) => n.name)).toEqual(['Radio 9', null, null, 'Radio 9'])
    board.undo()
    expect(names()).toEqual(['Equipment 1', 'Equipment 2', 'Equipment 3', 'Equipment 1'])
  })
  it('keeps the name it had in SIMOLA, not the one from the drawing, for the tray', () => {
    board.change('n1', { name: 'Radio, tower end' })
    board.removeNode('n1')
    expect(waiting()).toContain('Equipment 1')
  })
  it('connects two things once per kind of line, never with itself', () => {
    expect(board.connect('n1', 'n1')).toBe(false)
    expect(board.connect('n2', 'n1', 'cable')).toBe(false)
    expect(board.connect('n2', 'n1', 'power')).toBe(true)
    expect(board.state.value.links.map((l) => l.id)).toEqual(['l1', 'l2'])
  })
  it('an area knows what stands in it, and leaves it standing when it goes', () => {
    expect(board.membersOf('a1').map((m) => m.id)).toEqual(['n1', 'n2'])
    board.removeArea('a1')
    expect(ids()).toHaveLength(3)
  })
  it('counts as changed only until everything is undone', () => {
    expect(board.canUndo.value).toBe(false)
    board.change('n1', { icon: 'pc' })
    board.changeLink('l1', 'cable') // the same kind: no change
    board.undo()
    expect(board.canUndo.value).toBe(false)
    expect(board.byId('n1')?.icon).toBe('box')
  })

  it('ticks a piece of equipment in every box of it, and keeps the tick when it is saved', () => {
    board.again('n1')
    board.check('n1', 'alert')
    const boxes = board.state.value.nodes.filter((n) => n.equipment?.id === 1)
    expect(boxes.map((n) => n.check)).toEqual(['alert', 'alert'])
    expect(draftOf(board.state.value, 1).nodes.map((n) => n.check)).toEqual(['alert', null, null, 'alert'])
    board.undo()
    expect(board.byId('n1')!.check).toBeNull()
  })
})
