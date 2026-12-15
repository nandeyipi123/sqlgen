-- =============================================================
-- O2 干扰表治理 + 错配枚举修复（ds_id=2，幂等）
-- 由 server/app/tools/clean_epmp_noise.py 生成；仅作用于本地平台库 sqlgen
-- 生成时间：2026-12-15 13:17:38
-- 安全：只 UPDATE ds_id=2；不触碰 t_sql_example / t_chat_* / 现有评测集；可重复执行
-- =============================================================
SET NAMES utf8mb4;
START TRANSACTION;

-- 1) 权限系统表移出核心池 → 关注但不注入 prompt
UPDATE `t_table_dict` SET `pool_status` = 2
 WHERE `ds_id` = 2 AND `table_name` IN ('ac_resource', 'ac_role', 'ac_role_resource');

-- 2) ac_user 是系统操作员/收费员表，与客户业务无关
UPDATE `t_table_dict` SET `business_name` = '系统操作员/收费员表'
 WHERE `ds_id` = 2 AND `table_name` = 'ac_user';

-- 3) ac_user 隐私/认证列标记弃用（不再参与 prompt 注入与字段白名单）
UPDATE `t_column_dict` SET `is_deprecated` = 1
 WHERE `ds_id` = 2 AND `table_name` = 'ac_user' AND `column_name` IN ('password', 'blood_type', 'height', 'weight', 'feature', 'birthday', 'photo', 'qq', 'wx', 'pwd_changed', 'need_auth_code', 'account_non_locked', 'change_time', 'recommended_role', 'recommended', 'code');

-- 4) 清空 ac_user / m_c_market_userinfo 被误标为 statusCode 的枚举映射
UPDATE `t_column_dict` SET `code_type` = NULL, `code_type_source` = NULL
 WHERE `ds_id` = 2 AND `table_name` IN ('ac_user', 'm_c_market_userinfo')
   AND `code_type` = 'statusCode';

COMMIT;

-- 验证（执行后）：
--   SELECT table_name,pool_status,business_name FROM t_table_dict WHERE ds_id=2 AND table_name IN ('ac_resource','ac_role','ac_role_resource','ac_user');
--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND table_name='ac_user' AND is_deprecated=1;   -- 期望 16
--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND table_name IN ('ac_user','m_c_market_userinfo') AND code_type='statusCode'; -- 期望 0
--   SELECT COUNT(*) FROM t_table_dict WHERE ds_id=2 AND pool_status=1;  -- 仍为 60（ac_user 保留在核心池）
