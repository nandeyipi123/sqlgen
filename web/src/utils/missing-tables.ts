/**
 * 范例保存/启用/导入后，统一提示表池变化（M29-C）
 * - poolAddedTables：已自动纳入核心表池
 * - noColumnTables：字典存在但无字段，无法自动入池
 * - missingTables：字典里没有，引导去数据源导入 DDL
 * 旧后端不返回这些字段时，不弹任何窗口。
 */
import { ElMessageBox } from 'element-plus'

export interface ExampleTableChangeInfo {
  poolAddedTables?: string[]
  noColumnTables?: string[]
  missingTables?: string[]
}

export async function promptMissingTables(
  missingTables: string[] | undefined,
  onGoDatasource: () => void,
): Promise<void> {
  if (missingTables === undefined || missingTables.length === 0) return
  try {
    await ElMessageBox.confirm(
      `当前系统没有以下表：${missingTables.join('、')}。\n\n请先到【数据源】页手动导入这些表的 DDL，否则该范例无法生成/校验。`,
      '范例引用了不存在的表',
      {
        type: 'warning',
        confirmButtonText: '前往数据源',
        cancelButtonText: '稍后处理',
        distinguishCancelAndClose: true,
      },
    )
    onGoDatasource()
  } catch {
    // 用户选择稍后处理，不影响已保存的范例
  }
}

/** 统一提示：自动入池 → 无字段 → 缺表（缺表最后，避免后续弹窗被跳转打断） */
export async function promptExampleTableChanges(
  result: ExampleTableChangeInfo,
  onGoDatasource: () => void,
): Promise<void> {
  const poolAdded = result.poolAddedTables ?? []
  const noColumn = result.noColumnTables ?? []
  const missing = result.missingTables ?? []

  if (poolAdded.length > 0) {
    try {
      await ElMessageBox.alert(
        `已自动将以下表纳入核心表池：${poolAdded.join('、')}。\n\n下次提问起模型即可见这些表。`,
        '已自动纳入核心表池',
        { type: 'success', confirmButtonText: '知道了' },
      )
    } catch {
      // 关闭弹窗不影响后续提示
    }
  }

  if (noColumn.length > 0) {
    try {
      await ElMessageBox.alert(
        `以下表存在但没有字段字典，无法自动纳入核心表池：${noColumn.join('、')}。\n\n请先到【数据源】页同步字典或导入表结构。`,
        '以下表没有字段字典',
        { type: 'warning', confirmButtonText: '知道了' },
      )
    } catch {
      // 忽略关闭
    }
  }

  await promptMissingTables(missing, onGoDatasource)
}
