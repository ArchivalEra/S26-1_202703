/**
 * 构建期符号环境 —— 三层显式锚定，零回退
 *
 * 派生自 S26-1_202609：内容表已清空，按新学期课程按需登记。
 */

/** 符号包注册表：包名 → 符号页路径（页面里的围栏就是包内容）。 */
export const SYMBOL_PACKS = {};

/** 课程环境表：课程名 → 环境变量。没出现的课 = 零符号行为。 */
export const COURSE_ENV = {};

/** 显式构建段（可选）：[{ label, env: {符号: 包名}, pages: [相对路径…] }]。 */
export const BUILD_PHASES = [];
