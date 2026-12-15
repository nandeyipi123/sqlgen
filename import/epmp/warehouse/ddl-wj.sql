-- 数仓 wj_pro_epmp 常用表的本地结构（DDL 注释取自生产 epmp 元数据导出）
-- 生成时间：2026-11-19 16:08:43
CREATE DATABASE IF NOT EXISTS `epmp_mock` DEFAULT CHARSET utf8mb4;
USE `epmp_mock`;

CREATE TABLE IF NOT EXISTS `ac_authz_domain` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `name` varchar(50) NULL COMMENT '名称',
  `code` varchar(50) NULL COMMENT '编码',
  `category` char(1) NULL COMMENT '用户分类。0：大集体登录用户；1：大用户登录用户',
  `description` varchar(200) NULL COMMENT '描述',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_authz_domain_res` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `authz_domain_id` varchar(32) NULL COMMENT '授权域id',
  `resource_id` varchar(32) NULL COMMENT '资源id',
  `check_state` varchar(50) NULL COMMENT '选中状态(checked：勾选、indeterminate：方块选中)',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_org` (
  `id` varchar(32) NOT NULL COMMENT 'ID',
  `name` varchar(50) NULL COMMENT '组织机构名称',
  `code` varchar(50) NULL COMMENT '编码',
  `short_code` varchar(10) NULL COMMENT '组织机构短码，要求唯一，用于扩展业务',
  `pid` varchar(32) NULL COMMENT '上级组织机构ID',
  `short_name` varchar(50) NULL COMMENT '简称',
  `type` varchar(32) NOT NULL COMMENT '类型：0：公司/单位，1：部门，2班组，3外部单位，4行政区域',
  `sub_type` varchar(8) NULL COMMENT '子类型(意义为各业务系统决定。电商：0：商家，1：服务商)',
  `level` char(1) NULL COMMENT '组织机构等级   0：省 1：市 2：县 3：所',
  `sort` int(11) NULL COMMENT '排序',
  `name_path` text NOT NULL COMMENT '名称路径',
  `id_path` text NOT NULL COMMENT 'id路径',
  `keyword_code` varchar(255) NULL COMMENT '关键字',
  `effective_time` datetime NULL COMMENT '生效时间',
  `expire_time` datetime NULL COMMENT '失效时间',
  `province` varchar(8) NULL COMMENT '省',
  `city` varchar(8) NULL COMMENT '市',
  `county` varchar(10) NULL COMMENT '区县',
  `ext_type` int(11) NULL COMMENT '扩展属性',
  `coordinates` varchar(100) NULL COMMENT '天地图的坐标',
  `coordinates_visit` varchar(100) NULL COMMENT '业务端使用的地图的坐标，比如高德的坐标',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `create_time` datetime NULL COMMENT '创建时间',
  `update_time` datetime NULL COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_org_role` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `org_id` varchar(32) NULL COMMENT '组织id',
  `role_id` varchar(32) NULL COMMENT '角色id',
  `type` tinyint(4) NULL COMMENT '类型 0所属的组织，1使用的组织，2管理的组织',
  `check_state` varchar(50) NULL COMMENT '选中状态',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_res_res_rel` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `res_id` varchar(32) NULL COMMENT '资源id',
  `res_id_rel` varchar(32) NULL COMMENT '关联的资源ID',
  `type` tinyint(4) NULL COMMENT '关系类型 0 父子关系',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_resource` (
  `id` varchar(32) NOT NULL COMMENT 'ID',
  `name` varchar(50) NULL COMMENT '名称',
  `code` varchar(255) NULL COMMENT '编码',
  `url` varchar(1000) NULL COMMENT '资源url',
  `type` varchar(8) NULL COMMENT '资源类型0菜单，1按钮，2流程资源,3隐藏资源，4：app首页顶部导航栏；5：app首页快捷菜单；6：app首页底部导航栏',
  `sort` int(11) NULL COMMENT '排序号',
  `auth_url` text NULL COMMENT '授权的url',
  `button_auth` char(1) NULL COMMENT '按钮权限（1：开启；0：关闭）',
  `description` text NULL COMMENT '描述',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  `icon` varchar(200) NULL,
  `on_blur_icon` varchar(100) NULL COMMENT '失去焦点图标',
  `on_blur_icon_file` mediumblob NULL COMMENT '失去焦点图标文件',
  `focus_icon` varchar(100) NULL COMMENT '获取焦点图标',
  `focus_icon_file` mediumblob NULL COMMENT '获取焦点图标文件',
  `menu_icon` varchar(100) NULL COMMENT '菜单图标',
  `menu_icon_file` text NULL COMMENT '菜单图标文件',
  `kjwz` text NULL,
  `sys_id` varchar(32) NULL COMMENT '应用系统id',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_role` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `name` varchar(50) NULL COMMENT '名称',
  `code` varchar(50) NULL COMMENT '编码',
  `description` text NULL COMMENT '角色描述',
  `type` char(1) NULL COMMENT '角色类型，0普通角色，1管理员角色',
  `is_common` tinyint(4) NULL COMMENT '是否为通用角色，1是通用角色，0是私有角色',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  `is_data` varchar(1) NULL,
  `status_` int(11) NULL COMMENT '角色状态：0:正常角色，1:注销角色',
  `keyword_code` varchar(255) NULL COMMENT '关键字',
  `category` char(2) NULL COMMENT '组织机构',
  `myxh` int(255) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_role_authz_domain` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `role_id` varchar(32) NULL COMMENT '角色id',
  `authz_domain_id` varchar(32) NULL COMMENT '授权域id',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_role_resource` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `role_id` varchar(32) NULL COMMENT '角色id',
  `resource_id` varchar(32) NULL COMMENT '资源id',
  `check_state` varchar(50) NULL COMMENT '选中状态',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_subsystem` (
  `id` varchar(32) NOT NULL,
  `name` varchar(100) NULL COMMENT '子系统名称',
  `secret` varchar(100) NULL COMMENT '票据',
  `client_id` varchar(64) NULL COMMENT '子系统id',
  `base_path` varchar(256) NULL COMMENT '平台根目录',
  `category` char(1) NULL COMMENT '平台分类。0：大集体平台； 1：大用户平台',
  `type` tinyint(1) NOT NULL COMMENT '平台类型。0：web系统；1：app系统，默认为0',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_user` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `login_name` varchar(50) NULL COMMENT '登录帐号名',
  `user_name` varchar(50) NULL COMMENT '姓名',
  `password` varchar(100) NULL COMMENT '密码',
  `category` char(1) NULL COMMENT '用户分类。0：大集体登录人员；1：客户登录人员；2：大用户登录人员',
  `sex` char(1) NULL COMMENT '性别',
  `blood_type` varchar(10) NULL COMMENT '血型',
  `height` float(5,2) NULL COMMENT '身高，单位：cm',
  `weight` float(5,2) NULL COMMENT '体重，单位：kg',
  `feature` varchar(100) NULL COMMENT '体貌特征',
  `birthday` date NULL COMMENT '生日',
  `mobile` varchar(15) NULL COMMENT '手机',
  `email` varchar(50) NULL COMMENT '邮箱',
  `idcard` varchar(18) NULL COMMENT '身份证',
  `tel` varchar(15) NULL COMMENT '电话',
  `address` varchar(100) NULL COMMENT '地址',
  `photo` varchar(100) NULL COMMENT '头像',
  `qq` varchar(50) NULL COMMENT 'QQ',
  `wx` varchar(50) NULL COMMENT '微信',
  `status_` int(11) NULL COMMENT '用户状态：0:正常用户，1:注销用户',
  `account_non_locked` int(11) NULL COMMENT '是否锁定，0：锁定，1：未锁定',
  `pwd_changed` tinyint(1) NULL COMMENT '是否已修改过密码，0：未修改，1已修改',
  `need_auth_code` tinyint(1) NULL COMMENT '登录是否需要手机验证码，0：需要，1：不需要;默认是需要',
  `keyword_code` varchar(255) NULL COMMENT '关键字',
  `change_time` varchar(32) NULL COMMENT '密码修改时间',
  `remark` varchar(500) NULL COMMENT '备注，客户大用户人员使用到',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_user` varchar(32) NULL COMMENT '更新人',
  `create_time` datetime NULL COMMENT '创建时间',
  `update_time` datetime NULL COMMENT '更新时间',
  `expire_time` date NULL COMMENT '失效时间',
  `dw_name` varchar(100) NULL COMMENT '单位',
  `recommended_role` varchar(2) NULL COMMENT '购买人角色',
  `recommended` varchar(100) NULL COMMENT '介绍人',
  `code` varchar(50) NULL COMMENT '没用，后期删掉',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_user_org` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `user_id` varchar(32) NULL COMMENT '用户ID',
  `org_id` varchar(32) NULL COMMENT '组织机构ID',
  `type` tinyint(4) NULL COMMENT '关系类型，0所属的组织，1兼职的组织，2管理的组织',
  `create_user` varchar(32) NULL COMMENT '创建人员id',
  `update_user` varchar(32) NULL COMMENT '更新人员ID',
  `create_time` datetime NULL COMMENT '创建时间',
  `update_time` datetime NULL COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_user_org_auth` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `user_id` varchar(32) NULL COMMENT '用户id',
  `org_id` varchar(32) NULL COMMENT '组织机构id',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_user_role` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `user_id` varchar(32) NULL COMMENT '用户id',
  `role_id` varchar(32) NULL COMMENT '角色id',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `ac_user_subsystem_rela` (
  `id` varchar(32) NOT NULL COMMENT 'id',
  `user_id` varchar(32) NULL COMMENT '用户id',
  `subsystem_id` varchar(32) NULL COMMENT '平台id',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` datetime NULL,
  `update_time` datetime NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `act_categroy_relation` (
  `id` varchar(32) NOT NULL,
  `create_time` datetime NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NULL,
  `update_user` varchar(32) NULL,
  `category_id` varchar(64) NULL,
  `deployment_id` varchar(64) NULL,
  `remarks` varchar(200) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `act_flow_category` (
  `id` varchar(32) NOT NULL,
  `create_time` datetime NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NULL,
  `update_user` varchar(32) NULL,
  `category_name` varchar(64) NULL,
  `level` varchar(10) NULL,
  `parent_id` varchar(64) NULL,
  `ramarks` varchar(250) NULL,
  `sort` varchar(5) NULL,
  `cate_code` varchar(45) NULL COMMENT '分类编码',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `act_hi_procinst` (
  `ID_` varchar(64) NOT NULL,
  `PROC_INST_ID_` varchar(64) NOT NULL,
  `BUSINESS_KEY_` varchar(255) NULL,
  `PROC_DEF_ID_` varchar(64) NOT NULL,
  `START_TIME_` datetime(3) NOT NULL,
  `END_TIME_` datetime(3) NULL,
  `DURATION_` bigint(20) NULL,
  `START_USER_ID_` varchar(255) NULL,
  `START_ACT_ID_` varchar(255) NULL,
  `END_ACT_ID_` varchar(255) NULL,
  `SUPER_PROCESS_INSTANCE_ID_` varchar(64) NULL,
  `DELETE_REASON_` varchar(4000) NULL,
  `TENANT_ID_` varchar(255) NULL,
  `NAME_` varchar(255) NULL,
  `PARENT_ID_` varchar(64) NULL,
  `ACT_ID_` varchar(255) NULL,
  PRIMARY KEY (`ID_`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `act_hi_taskinst` (
  `ID_` varchar(64) NOT NULL,
  `PROC_DEF_ID_` varchar(64) NULL,
  `TASK_DEF_KEY_` varchar(255) NULL,
  `PROC_INST_ID_` varchar(64) NULL,
  `EXECUTION_ID_` varchar(64) NULL,
  `NAME_` varchar(255) NULL,
  `PARENT_TASK_ID_` varchar(64) NULL,
  `DESCRIPTION_` varchar(4000) NULL,
  `OWNER_` varchar(255) NULL,
  `ASSIGNEE_` varchar(255) NULL,
  `START_TIME_` datetime(3) NOT NULL,
  `CLAIM_TIME_` datetime(3) NULL,
  `END_TIME_` datetime(3) NULL,
  `DURATION_` bigint(20) NULL,
  `DELETE_REASON_` varchar(4000) NULL,
  `PRIORITY_` int(11) NULL,
  `DUE_DATE_` datetime(3) NULL,
  `FORM_KEY_` varchar(255) NULL,
  `CATEGORY_` varchar(255) NULL,
  `TENANT_ID_` varchar(255) NULL,
  `CREATE_TIME_` datetime(3) NULL,
  PRIMARY KEY (`ID_`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `act_re_procdef` (
  `ID_` varchar(64) NOT NULL,
  `REV_` int(11) NULL,
  `CATEGORY_` varchar(255) NULL,
  `NAME_` varchar(255) NULL,
  `KEY_` varchar(255) NOT NULL,
  `VERSION_` int(11) NOT NULL,
  `DEPLOYMENT_ID_` varchar(64) NULL,
  `RESOURCE_NAME_` varchar(4000) NULL,
  `DGRM_RESOURCE_NAME_` varchar(4000) NULL,
  `DESCRIPTION_` varchar(4000) NULL,
  `HAS_START_FORM_KEY_` tinyint(4) NULL,
  `HAS_GRAPHICAL_NOTATION_` tinyint(4) NULL,
  `SUSPENSION_STATE_` int(11) NULL,
  `TENANT_ID_` varchar(255) NULL,
  PRIMARY KEY (`ID_`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `act_ru_execution` (
  `ID_` varchar(64) NOT NULL,
  `REV_` int(11) NULL,
  `PROC_INST_ID_` varchar(64) NULL,
  `BUSINESS_KEY_` varchar(255) NULL,
  `PARENT_ID_` varchar(64) NULL,
  `PROC_DEF_ID_` varchar(64) NULL,
  `SUPER_EXEC_` varchar(64) NULL,
  `ACT_ID_` varchar(255) NULL,
  `IS_ACTIVE_` tinyint(4) NULL,
  `IS_CONCURRENT_` tinyint(4) NULL,
  `IS_SCOPE_` tinyint(4) NULL,
  `IS_EVENT_SCOPE_` tinyint(4) NULL,
  `SUSPENSION_STATE_` int(11) NULL,
  `CACHED_ENT_STATE_` int(11) NULL,
  `TENANT_ID_` varchar(255) NULL,
  `NAME_` varchar(255) NULL,
  `LOCK_TIME_` timestamp(3) NULL,
  PRIMARY KEY (`ID_`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `act_task_config` (
  `id` varchar(32) NOT NULL,
  `create_time` datetime NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NULL,
  `update_user` varchar(32) NULL,
  `assignees` longtext NULL,
  `pro_def_id_` varchar(100) NULL,
  `expression` longtext NULL,
  `task_def_key_` varchar(255) NULL,
  `task_name` varchar(100) NULL,
  `serial_number` int(11) NULL,
  `resource` longtext NULL,
  `same_task_man` varchar(200) NULL,
  `url` longtext NULL,
  `orgId` varchar(32) NULL,
  `assignee_role` longtext NULL,
  `msg_temp_id` varchar(32) NULL,
  `level_org` varchar(32) NULL,
  `groovy_key` varchar(100) NULL COMMENT 'groovy脚本字段',
  `bean_name` varchar(200) NULL COMMENT '对应的Bean',
  `announce_time` int(11) NULL COMMENT '预警时间',
  `super_time` int(11) NULL COMMENT '超期时间',
  `flag` varchar(2) NULL COMMENT '是否需要表达式判断',
  `rule_code` varchar(200) NULL COMMENT '表达式规则编码',
  `back_bean` varchar(200) NULL COMMENT '回退类',
  `jump_bean` varchar(200) NULL COMMENT '调度类',
  `stop_bean` varchar(200) NULL COMMENT '终止类',
  `business_stop_bean` varchar(200) NULL COMMENT '业务终止类名称',
  `judge_back` varchar(1) NULL COMMENT '判断是否需要回退',
  `judge_stop` varchar(1) NULL COMMENT '判断是否终止',
  `judge_jump` varchar(1) NULL COMMENT '判断是否调度',
  `jump_flow` varchar(200) NULL COMMENT '调度子流程',
  `abort_flow` varchar(200) NULL COMMENT '终止子流程',
  `term_json` text NULL COMMENT '条件json串儿',
  `stop_flag` varchar(1) NULL COMMENT '判断是否可终止',
  `recall_flag` varchar(1) NULL COMMENT '是否允许召回  1允许 0不允许',
  `validate_groovy_key` varchar(100) NULL COMMENT '验证专用groovyKey',
  `sms_flag` varchar(1) NULL COMMENT '是否发送短信  1是  0否',
  `sms_template_code` varchar(100) NULL COMMENT '短信模板编码',
  `message_push_types` varchar(100) NULL COMMENT '消息推送类型，对应的码表项为m_p_code中的messagePushType，此处存储的为码表值合集',
  `backed_bean` varchar(200) NULL COMMENT '作为目标环节回退时的校验',
  `send_way` varchar(8) NULL COMMENT '发送方式   1直接发送   2 选人发送',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `act_task_config_extend` (
  `id` varchar(32) NOT NULL,
  `create_time` datetime NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NULL,
  `update_user` varchar(32) NULL,
  `assignees` longtext NULL,
  `pro_def_id_` varchar(100) NULL,
  `expression` longtext NULL,
  `task_def_key_` varchar(255) NULL,
  `task_name` varchar(100) NULL,
  `serial_number` int(11) NULL,
  `resource` longtext NULL,
  `same_task_man` varchar(200) NULL,
  `url` longtext NULL,
  `orgId` varchar(32) NULL,
  `org_no` varchar(32) NULL COMMENT '流程配置所属管理单位',
  `assignee_role` longtext NULL,
  `msg_temp_id` varchar(32) NULL,
  `level_org` varchar(32) NULL,
  `groovy_key` varchar(100) NULL COMMENT 'groovy脚本字段',
  `bean_name` varchar(200) NULL COMMENT '对应的Bean',
  `announce_time` int(11) NULL COMMENT '预警时间',
  `super_time` int(11) NULL COMMENT '超期时间',
  `flag` varchar(2) NULL COMMENT '是否需要表达式判断',
  `rule_code` varchar(200) NULL COMMENT '表达式规则编码',
  `back_bean` varchar(200) NULL COMMENT '回退类',
  `jump_bean` varchar(200) NULL COMMENT '调度类',
  `stop_bean` varchar(200) NULL COMMENT '终止类',
  `business_stop_bean` varchar(200) NULL COMMENT '业务终止类名称',
  `judge_back` varchar(1) NULL COMMENT '判断是否需要回退',
  `judge_stop` varchar(1) NULL COMMENT '判断是否终止',
  `judge_jump` varchar(1) NULL COMMENT '判断是否调度',
  `jump_flow` varchar(200) NULL COMMENT '调度子流程',
  `abort_flow` varchar(200) NULL COMMENT '终止子流程',
  `term_json` text NULL COMMENT '条件json串儿',
  `stop_flag` varchar(1) NULL COMMENT '判断是否可终止',
  `effective_flag` varchar(2) NULL COMMENT '生效标识',
  `recall_flag` varchar(1) NULL COMMENT '是否允许召回  1允许 0不允许',
  `validate_groovy_key` varchar(100) NULL COMMENT '验证专用groovyKey',
  `sms_flag` varchar(1) NULL COMMENT '是否发送短信  1是  0否',
  `sms_template_code` varchar(100) NULL COMMENT '短信模板编码',
  `message_push_types` varchar(100) NULL COMMENT '消息推送类型，对应的码表项为m_p_code中的messagePushType，此处存储的为码表值合集',
  `backed_bean` varchar(200) NULL COMMENT '作为目标环节回退时的校验',
  `send_way` varchar(8) NULL COMMENT '发送方式   1直接发送   2 选人发送',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `cmo_todo_task` (
  `id` varchar(32) NOT NULL,
  `process_status` varchar(10) NULL,
  `business_code` longtext NULL,
  `business_code_name` varchar(100) NULL,
  `business_data_id` varchar(32) NULL,
  `memo` longtext NULL,
  `operation_url` varchar(2000) NULL,
  `receiver_id` varchar(32) NULL,
  `sender_id` varchar(32) NULL,
  `task_id` varchar(255) NULL,
  `task_name` varchar(255) NULL,
  `task_code` varchar(100) NULL COMMENT '环节编码',
  `task_state` int(11) NULL,
  `time_limit` datetime NULL,
  `create_time` datetime NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NULL,
  `update_user` varchar(32) NULL,
  `bean_name` varchar(200) NULL COMMENT '对应的Bean',
  `announce_time` datetime NULL COMMENT '预警时间',
  `super_time` datetime NULL COMMENT '超期时间',
  `sender_name` varchar(100) NULL COMMENT '发起人的名称',
  `receiver_name` varchar(100) NULL COMMENT '接收人名称',
  `domain` varchar(100) NULL COMMENT '所属业务域',
  `content` varchar(1000) NULL COMMENT '消息内容',
  `send_time` varchar(100) NULL COMMENT '申请编号',
  `app_no` varchar(100) NULL COMMENT '申请编号',
  `process_instance_id` varchar(100) NULL COMMENT '流程实例ID',
  `org_id` varchar(100) NULL COMMENT '单位id',
  `org_name` varchar(100) NULL COMMENT '单位名称',
  `receiver_time` datetime NULL COMMENT '接收时间',
  `claim_time` datetime NULL COMMENT '签收时间',
  `claim_userid` varchar(100) NULL COMMENT '签收人ID',
  `claim_username` varchar(100) NULL COMMENT '签收人名称',
  `claim_status` varchar(100) NULL COMMENT '签收状态',
  `proc_def_key` varchar(100) NULL COMMENT '流程定义的key',
  `confirm_time` datetime NULL COMMENT '确认时间',
  `task_overdue_flag` char(1) NULL COMMENT '环节超期标志  1是 0否',
  `process_alarm_time` datetime NULL COMMENT '流程预警时间',
  `process_due_time` datetime NULL COMMENT '流程超期时间',
  `process_overdue_flag` char(1) NULL COMMENT '流程超期标志  1是  0否',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `cmo_todo_task_history` (
  `id` varchar(32) NOT NULL,
  `create_time` datetime NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NULL,
  `update_user` varchar(32) NULL,
  `business_code` varchar(50) NULL,
  `business_code_name` varchar(100) NULL,
  `business_data_id` varchar(32) NULL,
  `gen_date` datetime NULL,
  `memo` longtext NULL,
  `operation_url` varchar(2000) NULL,
  `receiver_id` varchar(32) NULL,
  `sender_id` varchar(32) NULL,
  `task_id` varchar(255) NULL,
  `task_name` varchar(255) NULL,
  `task_code` varchar(100) NULL COMMENT '环节编码',
  `task_state` int(11) NULL,
  `time_limit` datetime NULL,
  `process_status` varchar(10) NULL,
  `bean_name` varchar(200) NULL COMMENT '对应的bean',
  `announce_time` datetime NULL COMMENT '预警时间',
  `super_time` datetime NULL COMMENT '超期时间',
  `sender_name` varchar(100) NULL COMMENT '发起人的名称',
  `receiver_name` varchar(100) NULL COMMENT '接收人名称',
  `domain` varchar(100) NULL COMMENT '所属业务域',
  `content` varchar(1000) NULL COMMENT '消息内容',
  `send_time` varchar(100) NULL COMMENT '申请时间',
  `app_no` varchar(100) NULL COMMENT '申请编号',
  `process_instance_id` varchar(100) NULL COMMENT '流程实例ID',
  `org_id` varchar(100) NULL COMMENT '单位id',
  `org_name` varchar(100) NULL COMMENT '单位名称',
  `receiver_time` datetime NULL COMMENT '接收时间',
  `claim_time` datetime NULL COMMENT '签收时间',
  `claim_userid` varchar(100) NULL COMMENT '签收人ID',
  `claim_username` varchar(100) NULL COMMENT '签收人名称',
  `claim_status` varchar(100) NULL COMMENT '签收状态',
  `proc_def_key` varchar(100) NULL COMMENT '流程定义的key',
  `confirm_time` datetime NULL COMMENT '确认时间',
  `task_overdue_flag` char(1) NULL COMMENT '环节超期标志  1是 0否',
  `process_alarm_time` datetime NULL COMMENT '流程预 警时间',
  `process_due_time` datetime NULL COMMENT '流程超期时间',
  `process_overdue_flag` char(1) NULL COMMENT '流程超期标志  1是  0否',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `com_flow_approve` (
  `id` varchar(32) NOT NULL COMMENT '审批的内部唯一标识。',
  `instance_id` varchar(32) NULL COMMENT '活动实例的内部唯一标识，可采用顺序号编码。',
  `org_no` varchar(32) NOT NULL COMMENT '供电单位编码，引用组织类代码。',
  `dept_no` varchar(32) NULL COMMENT '审批部门，引用组织类代码。',
  `approver_name` varchar(32) NULL COMMENT '审批人',
  `appr_date` date NULL COMMENT '审批时间',
  `appr_rslt` varchar(8) NULL COMMENT '审批结果：01 通过、02 不通过',
  `appr_opinion` varchar(256) NULL COMMENT '审批意见',
  `status_code` varchar(8) NULL COMMENT '审批状态：01 待审、02 已审。',
  `appr_veri_flag` varchar(8) NULL COMMENT '审批审核标志：01审批、02审核。',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `business_code` varchar(8) NULL COMMENT '审批环节编码具体的环节代码',
  `business_id` varchar(32) NULL COMMENT '业务id，主要用于关联业务表信息',
  `var1_name` varchar(100) NULL COMMENT '变量名1',
  `var1_value` char(1) NULL COMMENT '变量值1',
  `task_id` varchar(32) NULL COMMENT '业务环节ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_acct_bal` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `charge_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号。',
  `prepay_bal` decimal(18,2) NULL COMMENT '预收余额:通过预收电费、退电费等转成的预收余额。',
  `freeze_amt` decimal(18,2) NULL COMMENT '冻结金额:因各种特殊原因，需要暂时冻结，不能用于冲抵电费的预收',
  `chg_bal` decimal(18,2) NULL COMMENT '调尾余额:最后一次收费时，产生的调尾金额',
  `transit_note_bal` decimal(18,2) NULL COMMENT '在途票据余额:未到账支票余额',
  `org_no` varchar(32) NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `prepay_code` varchar(8) NULL COMMENT '预收类型,对应的码表项为prepeyCode',
  `check_amt` decimal(18,2) NULL COMMENT '锁定金额：流程中在途金额',
  `card_bal` double(18,2) NULL COMMENT '卡表用户预售电余额',
  `bal_type` varchar(8) NULL COMMENT '余额类别',
  `write_flag` varchar(8) NULL COMMENT '1-已写卡，0-未写卡',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_acct_bal_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `charge_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号。',
  `prepay_bal` decimal(18,2) NULL COMMENT '通过预收电费、退电费等转成的预收余额。',
  `freeze_amt` decimal(18,2) NULL COMMENT '因各种特殊原因，需要暂时冻结，不能用于冲抵电费的预收',
  `chg_bal` decimal(18,2) NULL COMMENT '最后一次收费时，产生的调尾金额',
  `transit_note_bal` decimal(18,2) NULL COMMENT '未到账支票余额',
  `org_no` varchar(16) NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `oprat_date` date NULL COMMENT '产生预收时间',
  `create_time` datetime NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NULL,
  `update_user` varchar(32) NULL,
  `check_amt` decimal(18,2) NULL COMMENT '锁定金额：流程中在途金额',
  `prepay_code` varchar(8) NULL COMMENT '预收类型,对应的码表项为prepeyCode',
  `bal_type` varchar(8) NULL COMMENT '余额类别',
  `write_flag` varchar(8) NULL COMMENT '1-已写卡，0-未写卡',
  `notified_flag` int(11) NULL COMMENT '是否已经通知费控基准比较',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_cashchk_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `cashchk_emp_no` varchar(32) NULL COMMENT '解款人员，同操作员',
  `settle_mode` varchar(8) NULL COMMENT '结算方式：现金、转账支票、本票、承兑汇票、pos刷卡、充值卡、坏账核销、列账单、转账、内部转账',
  `cashchk_amt` decimal(18,2) NULL COMMENT '解款金额：  解款金额，描述收费员解款的总金额。',
  `cashchk_date` datetime NULL COMMENT '解款日期',
  `settle_note_no` varchar(32) NULL COMMENT '票据号码：转账支票、本票、承兑汇票的原始票据号码',
  `settle_bank_code` varchar(8) NULL COMMENT '票据结算银行。',
  `cashchk_bank_code` varchar(32) NULL COMMENT '解款银行，操作员解款目标银行。',
  `cashchk_bank_acct` varchar(32) NULL COMMENT '解款目标银行帐号，电力企业内部帐号。',
  `accountant_no` varchar(16) NULL COMMENT '到帐处理人员，同操作员。',
  `dispose_date` datetime NULL COMMENT '电力企业内部记帐入帐日期。',
  `acct_status_code` varchar(8) NULL COMMENT '到帐状态：在途，入帐、退票',
  `arrive_date` datetime NULL COMMENT '解款入电力企业帐户日期。',
  `bank_note_no` varchar(32) NULL COMMENT '银行入帐返回的单据号。',
  `acct_book_id` bigint(20) NULL COMMENT '到帐记账编号，触发到帐会计事务制作会计分录时，用于获取到帐金额',
  `org_no` varchar(32) NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `rcv_org_no` varchar(32) NULL COMMENT '用于记录收款动作单位',
  `cash_batch_no` varchar(20) NULL COMMENT '用于解款单和银行存款对账单的对账关系',
  `terminal_no` varchar(32) NULL COMMENT '终端编号',
  `capital_no` varchar(32) NULL COMMENT '资金编号',
  `receipt_id` bigint(20) NULL COMMENT '交接单记录',
  `relate_no` varchar(16) NULL COMMENT '用于区分解款批号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `check_date` varchar(8) NULL COMMENT '核定日期',
  `check_stat` varchar(8) NULL COMMENT '核定状态',
  `check_emp_no` varchar(32) NULL COMMENT '核定人员',
  `CASHCHK_DAY` varchar(8) NULL COMMENT '解款日期',
  `FEE_TYPE` varchar(8) NULL COMMENT '费用类别：YWFSF:业务费收费DFSF:电费收费',
  `CHARGE_DAY` varchar(8) NULL COMMENT '收费日期',
  `PAY_MODE` varchar(16) NULL COMMENT '缴费方式',
  `CONS_BANK_ACCT` varchar(32) NULL COMMENT '出票人账号',
  `PAYMENT_BATCH_NO` varchar(32) NULL COMMENT '缴费批次号',
  `branch_id` bigint(20) NULL COMMENT '收费网点标识',
  `conf_id` bigint(20) NULL COMMENT '银行帐号标识',
  `dept_no` varchar(32) NULL COMMENT '收款部门：收款部门',
  `cashchk_remark` varchar(768) NULL COMMENT '解款备注(收费年月|生效标志)',
  `cashchk__amt` double(18,2) NULL COMMENT '解款金额:解款金额，描述收费员解款的总金额。',
  `cashchk_no` varchar(38) NULL COMMENT '解款编号：按各网省需求对解款编号给予一定的定义',
  `print_flag` varchar(16) NULL COMMENT '打印标志：01：打印，02：未打印',
  `sumcashchk_no` varchar(32) NULL COMMENT '汇总解款编号',
  `sumcashchk_emp` varchar(16) NULL COMMENT '汇总解款操作员',
  `sumcashchk_date` varchar(8) NULL COMMENT '处理日期(对应sumcashchk_type动作的日期)',
  `sumcashchk_mode` varchar(32) NULL COMMENT '汇总解款模式',
  `sumcashchk_type` varchar(32) NULL COMMENT '01:银行确认; 02:银行撤单; 03:人工确认',
  `bank_dept` varchar(32) NULL COMMENT '银行网点号',
  `report_no` bigint(16) NULL COMMENT '报表编号',
  `rpt_id` bigint(16) NULL COMMENT '汇总报表编号',
  `type_code` varchar(8) NULL COMMENT '收费类型(收取预收等)',
  `search_id` varchar(16) NULL COMMENT '检索编号.甘肃特殊的解款模式用(一种特殊的账务收款)',
  `accountchk_field` varchar(256) NULL COMMENT '对账字段：主要用于湖北根据银行给的流水号对账，和浙江的现金解款对账需要，存放对账关键信息',
  `bank_arrive_date` varchar(8) NULL COMMENT '进账单日期',
  `agent_no` varchar(16) NULL COMMENT '代理商编号',
  `bank_no` varchar(16) NULL COMMENT '银行单据号码',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_charge_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `charge_id` bigint(20) NOT NULL COMMENT '收费id',
  `org_no` varchar(50) NOT NULL COMMENT '管理单位code',
  `org_name` varchar(50) NOT NULL COMMENT '管理单位名称',
  `cons_no` varchar(16) NULL COMMENT '用户编号',
  `cons_name` varchar(256) NULL COMMENT '用户名称',
  `charge_ym` mediumint(6) NOT NULL COMMENT '收费年月',
  `charge_date` datetime NOT NULL COMMENT '收费日期',
  `pay_mode` varchar(8) NULL COMMENT '收费方式分类与代码。',
  `settle_mode` varchar(8) NULL COMMENT '结算方式',
  `rcv_amt` decimal(18,2) NOT NULL COMMENT '收费金额',
  `correct_id` bigint(20) NULL COMMENT '冲正id',
  `org_no_1` varchar(50) NOT NULL COMMENT '总公司code',
  `org_name_1` varchar(50) NOT NULL COMMENT '总公司单位名称',
  `org_no_2` varchar(50) NOT NULL COMMENT '集团code',
  `org_name_2` varchar(50) NOT NULL COMMENT '集团单位名称',
  `org_no_3` varchar(50) NOT NULL COMMENT '县公司code',
  `org_name_3` varchar(50) NOT NULL COMMENT '县公司单位名称',
  `org_no_4` varchar(50) NOT NULL COMMENT '供电所code',
  `org_name_4` varchar(50) NOT NULL COMMENT '供电所单位名称',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_fs_pay_info` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `calc_id` bigint(20) NULL COMMENT '电费计算标识，来源于电费计算过程',
  `amt_sort` varchar(8) NULL COMMENT '按产生应付的来源分类，包括正常电费、退补电费等。',
  `pay_ym` varchar(6) NULL COMMENT '应付年月',
  `gc_no` varchar(16) NULL COMMENT '发电客户编号，用于描述属性归属，选自发电客户编号。购电侧存储发电厂编号',
  `org_no` varchar(16) NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `t_pur_pq` bigint(16) NULL COMMENT '上网关口计量的总上网电量,购电侧存储总上网电量',
  `t_gra_pq` bigint(16) NULL COMMENT '发电关口计量的总发电量',
  `pay_amt` decimal(18,2) NULL COMMENT '应付金额包括应付上网购电费和应付补助款',
  `pay_pur_amt` decimal(18,2) NULL COMMENT '应付购电款金额,购电侧存储应付电费',
  `pay_gra_amt` decimal(18,2) NULL COMMENT '应付补助款金额',
  `paied_pur_amt` decimal(18,2) NULL COMMENT '实付购电款的金额',
  `paied_gra_amt` decimal(18,2) NULL COMMENT '实付补助款的金额',
  `pur_tax_amt` decimal(18,2) NULL COMMENT '上网购电款税额,购电侧存储税额',
  `gra_tax_amt` decimal(18,2) NULL COMMENT '总补助款税额',
  `tax_amt` decimal(18,2) NULL COMMENT '增值税用户需要交纳的增值税税额',
  `release_date` varchar(8) NULL COMMENT '描述电费发行日期',
  `owe_amt` decimal(18,2) NULL COMMENT '欠发电用户的费用',
  `settle_flag` varchar(8) NULL COMMENT '结清标志：
            01 已结清
            02 未结清',
  `print_mark` varchar(8) NULL COMMENT '打印标识：
            01 未打印
            02 已打印',
  `batch_id` bigint(20) NULL COMMENT '批次信息实体唯一标识',
  `status_code` varchar(32) NULL COMMENT '电费状态，01未锁定 02锁定',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `self_pq` bigint(20) NULL COMMENT '自发自用电量,购电侧存储过网电量',
  `this_month_use_hours` varchar(16) NULL COMMENT '当月的利用小时数',
  `this_year_use_hours` varchar(16) NULL COMMENT '当年的利用小时数',
  `total_use_hours` varchar(16) NULL COMMENT '累计的利用小时数',
  `back_flag` varchar(8) NULL COMMENT '撤还标识：0未撤还 1已撤还',
  `wnsg_pq` bigint(20) NULL COMMENT '网内收购电量,购电侧存储收购电量',
  `wwdx_pq` bigint(20) NULL COMMENT '网外代销电量,购电侧存储代销电量',
  `refusal_pq` bigint(20) NULL COMMENT '拒购电量,购电侧存储拒购电量',
  `pay_self_amt` decimal(18,2) NULL COMMENT '应收过网费,购电侧存储过网费',
  `back_flag_time` timestamp NULL COMMENT '撤还时间',
  `back_flag_user` varchar(32) NULL COMMENT '撤还操作人',
  `pay_market_amt` decimal(18,2) NULL COMMENT '应付市场化电费',
  `pay_diff_amt` decimal(18,2) NULL COMMENT '应付差价电费',
  `conduction_ym` varchar(10) NULL COMMENT '传导年月',
  `paied_market_amt` decimal(18,2) NULL COMMENT '实付市场化电费',
  `paied_diff_amt` decimal(18,2) NULL COMMENT '实付差价电费',
  `market_settle_pq` bigint(20) NULL COMMENT '市场化电费计算电量',
  `diff_settle_pq` bigint(20) NULL COMMENT '差价（机制）电费结算电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_inv` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `ver_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `note_no` varchar(32) NULL COMMENT '票据号码',
  `note_type_code` varchar(8) NULL COMMENT '票据类型：电费发票、电费收据、业务费发票、业务费收据',
  `note_status_code` varchar(8) NULL COMMENT '票据状态：库存未用、库存已用、已领用、已作废、已经丢失',
  `store_dept_no` varchar(32) NULL COMMENT '票据保管部门，同部门。',
  `keeper_no` varchar(32) NULL COMMENT '票据的保管人员，同操作员。',
  `org_no` varchar(32) NOT NULL,
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `remark` varchar(768) NULL COMMENT '作废原因',
  `note_use_state` varchar(8) NULL COMMENT '票据使用状态:01 已打印；02 已打印作废；03 未打印作废；04 冲红。',
  `rcvbl_amt_id` bigint(20) NULL COMMENT '应收电费标识',
  `acct_no` varchar(32) NULL COMMENT '收费操作批号',
  `rcvbl_amt` decimal(18,2) NULL COMMENT '电费金额',
  `penalty_amt` decimal(18,2) NULL COMMENT '违约金额',
  `busi_amt` decimal(18,2) NULL COMMENT '业务费金额',
  `prepay_amt` decimal(18,2) NULL COMMENT '预收金额',
  `rcv_amt` decimal(18,2) NULL COMMENT '收款金额',
  `rcved_amt` decimal(18,2) NULL COMMENT '实收金额',
  `emp_no` varchar(32) NULL COMMENT '打印人',
  `print_date` datetime NULL COMMENT '打印时间:打印时间',
  `cons_org_no` varchar(32) NULL COMMENT '用户管理单位',
  `cons_no` varchar(32) NULL COMMENT '用户编号',
  `rcvbl_ym` mediumint(6) NULL COMMENT '应收年月',
  `print_ym` varchar(6) NULL COMMENT '打印年月',
  `void_date` datetime NULL COMMENT '作废时间',
  `hand_in_date` datetime NULL COMMENT '票据上缴时间',
  `charge_id` bigint(20) NULL,
  `last_bal` decimal(18,2) NULL COMMENT '上次结余',
  `this_bal` decimal(18,2) NULL COMMENT '本次结余',
  PRIMARY KEY (`id`, `org_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_inv_print_flow` (
  `id` bigint(20) NOT NULL COMMENT '票据打印记录标识',
  `rcvbl_amt_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `note_id` bigint(19) NULL COMMENT '打印的发票的标识',
  `print_amt` decimal(18,2) NULL COMMENT '打印金额:发票打印金额',
  `print_num` int(11) NULL COMMENT '打印次数',
  `emp_no` varchar(32) NULL COMMENT '打印人',
  `print_date` datetime NULL COMMENT '打印时间',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NOT NULL COMMENT '单位编号',
  `print_ym` mediumint(6) NOT NULL COMMENT '打印年月',
  `type_code` varchar(8) NULL COMMENT '打印类别：01电费 02预收费',
  `rcvbl_ym` mediumint(6) NULL COMMENT '应收年月',
  `cons_no` varchar(32) NULL COMMENT '用户编号',
  `charge_id` bigint(20) NULL,
  PRIMARY KEY (`id`, `org_no`, `print_ym`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_invoice_billing_record` (
  `id` bigint(20) NOT NULL COMMENT '唯一标识',
  `note_id` varchar(32) NULL COMMENT '电子发票标识',
  `org_no` varchar(32) NULL COMMENT '单位代码',
  `amt_type` varchar(8) NULL COMMENT '电费类别:电费,违约金',
  `cons_no` varchar(16) NULL COMMENT '用户编号',
  `status` varchar(2) NULL COMMENT '开票状态',
  `billing_date` datetime NULL COMMENT '开具日期',
  `billing_no` varchar(32) NULL COMMENT '开具人员',
  `amt_ym` varchar(6) NULL COMMENT '电费年月',
  `file_id` varchar(32) NULL COMMENT '文件ID',
  `invoice_code` varchar(32) NULL COMMENT '发票代码',
  `invoice_num` varchar(32) NULL COMMENT '发票号码',
  `sell_no` varchar(32) NULL COMMENT '销售单号',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `note_type_code` varchar(8) NULL COMMENT '增值税专票02，增值税普票06',
  `pdf_url` varchar(500) NULL COMMENT '电子发票链接',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_issue_info` (
  `id` bigint(20) NOT NULL COMMENT '唯一标识',
  `amt_type` varchar(2) NULL COMMENT '电费类型',
  `invoice_type` varchar(5) NULL COMMENT '发票类型：bs：数电专票 pc:数电普票',
  `serial_no` varchar(32) NULL COMMENT '数电发票开具请求流水号',
  `invoice_code` varchar(32) NULL COMMENT '发票代码',
  `invoice_num` varchar(32) NULL COMMENT '发票号码',
  `invoice_date` varchar(32) NULL COMMENT '发票开具时间',
  `request_body` mediumtext NULL COMMENT '开具请求报文',
  `response_body` mediumtext NULL COMMENT '开具响应报文',
  `email` varchar(20) NULL COMMENT '开具发送邮箱',
  `remark` varchar(200) NULL COMMENT '开具备注',
  `pdf_url` varchar(200) NULL COMMENT '版式文件地址',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `invoice_money` decimal(20,2) NULL COMMENT '发票金额',
  `invoice_tax` decimal(20,2) NULL COMMENT '发票税额',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_multi_person` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录外部唯一标识，产生规则为流水号',
  `cons_no` varchar(32) NOT NULL COMMENT '用户户号',
  `begin_month` varchar(10) NOT NULL COMMENT '生效月份起',
  `end_month` varchar(10) NOT NULL COMMENT '生效月份止',
  `apply_population` int(10) NOT NULL COMMENT '申请人数',
  `effect_population` int(10) NOT NULL COMMENT '生效人数',
  `level_raise_pq` bigint(20) NOT NULL COMMENT '月一阶梯电量提升值',
  `effect_flag` varchar(5) NOT NULL COMMENT '生效标志：0未生效 1生效',
  `create_time` timestamp NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新人',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_multi_person_det` (
  `id` bigint(20) NOT NULL COMMENT '主键id',
  `multi_person_id` bigint(20) NULL COMMENT 'm_a_multi_person主键',
  `cons_no` varchar(32) NULL COMMENT '户号',
  `cert_name` varchar(32) NULL COMMENT '姓名',
  `cert_no` varchar(32) NULL COMMENT '身份证号',
  `cert_type` varchar(8) NULL COMMENT '证件类型',
  `mobile` varchar(20) NULL COMMENT '手机号',
  `cert_expire_date` varchar(32) NULL COMMENT '证件失效日期',
  `addr` varchar(256) NULL COMMENT '户口簿或居住证地址',
  `effect_flag` varchar(8) NULL COMMENT '生效标识 码表 0 失效 1 生效',
  `create_time` timestamp NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新人',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_note_info` (
  `id` varchar(32) NOT NULL COMMENT '主键，唯一标识',
  `cons_no` varchar(16) NULL COMMENT '用户编号',
  `org_no` varchar(32) NOT NULL,
  `sell_no` varchar(32) NULL COMMENT '根据具体规则生成',
  `amt_ym` mediumint(6) NOT NULL COMMENT '电费年月',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号',
  `line_id` bigint(20) NULL COMMENT '线路',
  `tg_id` bigint(20) NULL COMMENT '台区',
  `print_date` datetime NULL COMMENT '发票打印日期',
  `status` char(2) NULL COMMENT '开票状态',
  `billing_date` date NULL COMMENT '开具发票时间',
  `invoice_code` varchar(32) NULL COMMENT '发票代码',
  `invoice_num` varchar(32) NULL COMMENT '发票号码',
  `url` varchar(128) NULL COMMENT '发票下载地址',
  `t_pq` bigint(20) NULL COMMENT '总电量',
  `t_amt` decimal(18,2) NULL COMMENT '总电费',
  `file_id` varchar(2000) NULL COMMENT '文件ID，发票存放到文件服务的文件ID,合并开票时，多张用，分隔',
  `print_status` char(2) NULL COMMENT '打印状态',
  `send_time` int(11) NULL COMMENT '推送次数',
  `amt_type` varchar(8) NULL COMMENT '电费类别:电费,违约金',
  `amt_date` date NULL COMMENT '收费日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  `red_times` int(11) NULL COMMENT '记录红冲次数',
  `rela_id` bigint(20) NULL COMMENT '关联Id',
  `inv_content_info` text NULL COMMENT '开具明细信息（json格式）',
  `page_num` varchar(16) NULL COMMENT '发票页码',
  `note_type_code` varchar(8) NULL COMMENT '增值税专票02，增值税普票06',
  `rela_ids` varchar(400) NULL COMMENT '记录开票的应收id',
  `remark` varchar(200) NULL COMMENT '开票备注',
  `ofd_file_id` varchar(100) NULL COMMENT 'ofd文件id',
  `ofd_url` varchar(200) NULL COMMENT 'odf链接地址',
  `xml_file_id` varchar(100) NULL COMMENT 'xml文件id',
  `xml_url` varchar(200) NULL COMMENT 'xml链接地址',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_pay_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `cashchk_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `acct_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号。',
  `org_no` varchar(32) NOT NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `charge_ym` mediumint(6) NOT NULL COMMENT '收费年月。',
  `charge_date` datetime NOT NULL COMMENT '收费日期。',
  `acct_ym` varchar(6) NULL COMMENT '用于描述帐务记帐年月',
  `type_code` varchar(8) NULL COMMENT '收费类型代码规则改为3级，第3级可自定义，1级分收费、退款、转账，1、2级代码如下：
            10 收费 分类用
            11 收电费  
            1101... 自定义
            12 收业务费  
            13 收电费与业务费  
            20 退款 分类用 
            21 退电费  
            22 退业务费  
            23 退预收费  
            30 转帐 分类用 
            3001 ... 自定义',
  `rcv_amt` decimal(18,2) NULL COMMENT '收款金额:收费金额，描述收取客户的总金额。',
  `this_chg` decimal(18,2) NULL COMMENT '本次调尾:本次调尾，上次调尾与应收金额计算出的调尾金额。',
  `last_chg` decimal(18,2) NULL COMMENT '上次调尾:上次调尾，上次计算收费时发生调尾计算结果值。',
  `charge_emp_no` varchar(32) NULL COMMENT '收费人员。',
  `pay_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.105收费方式分类与代码。包括
            01 电力机构
            0101 坐收
            0102 走收
            0103 自助缴费终端
            02 金融机构
            0201 代收
            0202 特约委托
            0203 代扣
            0204 自助缴费终端
            03 非金融机构
            0301 代收
            0302 充值卡
            0303 自助缴费终端',
  `settle_mode` varchar(8) NULL COMMENT '结算方式：现金、转账支票、本票、承兑汇票、pos刷卡、充值卡、坏账核销、列账单、转账、内部转账',
  `settle_note_no` varchar(32) NULL COMMENT '票据号码：转账支票、本票、承兑汇票的原始票据号码',
  `settle_bank_code` varchar(8) NULL COMMENT '票据结算银行。',
  `acct_no` varchar(32) NULL COMMENT '记账编号，触发会计事务制作会计分录时，用于获取费用金额。',
  `charge_remark` varchar(256) NULL COMMENT '收费备注。可以对特殊的收费记录备注信息。如冲正原因等',
  `dept_no` varchar(32) NULL COMMENT '用于操作员所在部门',
  `correct_id` bigint(20) NULL COMMENT '是否冲正标示',
  `rcv_org_no` varchar(32) NULL COMMENT '用于记录收款动作单',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `settle_no` varchar(16) NULL COMMENT '付款账号(收费界面银行票据号码)',
  `settle_cons_name` varchar(256) NULL COMMENT '付款客户名称（缴费人姓名）',
  `out_time` date NULL COMMENT '转出时间(收费时间.到账时间)',
  `in_bank` varchar(16) NULL COMMENT '到账银行（供电公司结款银行）',
  `note_id` varchar(32) NULL COMMENT '收据标识',
  `bank_date` varchar(8) NULL COMMENT '银行日期',
  `status_code` varchar(8) NULL COMMENT '收费状态',
  `relate_id` bigint(20) NULL COMMENT '批次号',
  `cons_bank_acct` varchar(32) NULL COMMENT '支票人账号',
  `branch_id` bigint(20) NULL COMMENT '网点ID',
  `prepay_code` varchar(8) NULL COMMENT '预收来源类型',
  `this_bal` decimal(18,2) NULL COMMENT '本次余额',
  `last_bal` decimal(18,2) NULL COMMENT '上次余额',
  `pay_ver` varchar(8) NULL COMMENT '收费版本,用来区分程序的版本,目前暂用于新旧版本业务费区分,新版本为''0202''(第一个02表示业务费,第二个表示版本),旧版本为空',
  `rcved_date` varchar(8) NULL COMMENT 'null',
  `stat_no` varchar(16) NULL COMMENT '浙江专用记账批号,用来锁定已生成凭证且发送财务的数据',
  `transfer_type` varchar(16) NULL COMMENT '互转类型,表示预收互转是同户互转还是异户互转: 01: 同户,02: 异户',
  `transfer_direction` varchar(16) NULL COMMENT '互转方向,表明从哪个预收类型转到预收类型,存储方法如下,如从普通预收到卡表预收,储存为:0104',
  `bal_type` varchar(8) NULL COMMENT '余额类别',
  `rela_id` bigint(20) NULL COMMENT '收费记录关联字段',
  `reserve_id` bigint(20) NULL COMMENT '预留字段',
  `correct_rela_id` bigint(20) NULL COMMENT '关联户单户冲正中主户缴费记录关联id',
  `notified_flag` int(10) NULL COMMENT '是否已经通知费控基准比较',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。后付费用户选择03，费控用户选择01或是04，默认选01',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_pc_tran` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `rcvbl_amt_id` bigint(20) NULL COMMENT '应收电费标识(必须)',
  `pl_org_code` varchar(32) NULL COMMENT '代收单位编号:代收单位编号，标识银行或其他代收单位。',
  `exchg_channel` varchar(8) NULL COMMENT '交易渠道:交易渠道：代收、pos机刷卡、手机支付、电话银行、网上银行、银行自助缴费终端',
  `cons_no` varchar(32) NOT NULL COMMENT '用户编号',
  `exchg_ym` varchar(6) NULL COMMENT '交易年月',
  `exchg_amt` decimal(18,2) NOT NULL COMMENT '交易金额:交易金额，交易获取的金额。',
  `acct_date` varchar(8) NULL COMMENT '账务日期:银行账务日期。',
  `exchg_date` varchar(8) NULL COMMENT '交易日期:交易日期。',
  `exchg_type_code` varchar(8) NULL COMMENT '交易类型:表示电费收费、电费冲正、业务费收费、业务费冲正、签约、解约、帐号更改等标识。',
  `remark` varchar(256) NULL COMMENT '备注:交易备注。',
  `org_no` varchar(32) NULL COMMENT '供电单位编号:用电客户所属的供电所，用于描述属性归属。',
  `last_chg` decimal(18,2) NOT NULL COMMENT '上次调尾',
  `this_chg` decimal(18,2) NOT NULL COMMENT '本次调尾',
  `bank_serial` varchar(96) NULL COMMENT '交易流水号：代收单位编号+yyyymmdd+序列号码（银行交易流水号）',
  `charge_emp_no` varchar(32) NULL COMMENT '收费员',
  `old_bankserial` varchar(96) NULL COMMENT '原交易流水号：代收单位编号+yyyymmdd+序列号码（银行交易流水号）',
  `branch_id` varchar(20) NULL COMMENT '银行网点号：银行网点编号',
  `acct_no` varchar(32) NULL COMMENT '记账批号',
  `rcv_org_no` varchar(32) NULL COMMENT '收款单位',
  `payment_batch_no` varchar(32) NULL COMMENT '缴费批次号',
  `check_status` varchar(8) NULL COMMENT '对账状态(01:未对账, 02:已对账) 详见标准代码:unbalstauts',
  `settle_mode` varchar(8) NULL COMMENT '结算方式',
  `settle_note_no` varchar(32) NULL COMMENT '结算票据号码',
  `branch_no` varchar(32) NULL COMMENT '网点编号',
  `terminal_type` varchar(32) NULL COMMENT '缴费终端类型',
  `terminal_no` varchar(32) NULL COMMENT '缴费终端编号',
  `fund_package` varchar(32) NULL COMMENT '资金打包编号',
  `electric_card_no` varchar(32) NULL COMMENT '电卡编号',
  `channel_no` varchar(16) NULL COMMENT '渠道商编号',
  `capital_no` varchar(32) NULL COMMENT '资金编号',
  `merchant_no` varchar(32) NULL COMMENT 'pos商户号',
  `pos_terminal_no` varchar(32) NULL COMMENT 'pos终端编号',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `charge_id` bigint(20) NULL COMMENT '收费记录标识',
  `upt_order_no` varchar(100) NULL COMMENT '清算平台订单编号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_prepay_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `charge_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `prepay_amt` decimal(18,2) NULL COMMENT '预收金额:预收金额。',
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号。',
  `org_no` varchar(32) NOT NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `prepay_date` varchar(8) NULL COMMENT '日期，发生预收变化的日期。',
  `prepay_ym` mediumint(6) NOT NULL COMMENT '预收年月，发生预收变化的年月。',
  `acct_no` varchar(32) NULL,
  `note_id` varchar(32) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `rcvbl_amt_id` bigint(20) NULL COMMENT '应收电费标识:本实体记录唯一标识，产生规则为流水号',
  `prepay_type` varchar(24) NULL COMMENT '预收类别',
  `prepay_code` varchar(8) NULL COMMENT '预收来源类型',
  `amt_type` varchar(8) NULL COMMENT '电费类别:包括正常电费,退补电费,分次划拨等',
  `bal_type` varchar(8) NULL COMMENT '余额类别',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_prepay_freeze` (
  `id` bigint(20) NOT NULL COMMENT '预收冻结信息标识:本实体记录唯一标识，产生规则为流水号',
  `cons_no` varchar(32) NULL COMMENT '用户编号:用户编号，用于描述属性归属，选自用电客户用户编号。',
  `org_no` varchar(32) NULL COMMENT '供电单位编号:用电客户所属的供电所，用于描述属性归属。',
  `emp_no` varchar(32) NULL COMMENT '操作员编号:进行冻结、解冻操作的人员',
  `oper_amt` decimal(18,2) NULL COMMENT '操作金额:金额，发生冻结，解冻的金额。',
  `oper_time` datetime NULL COMMENT '操作时间:时间，发生冻结，解冻的时间。',
  `oper_date` varchar(8) NULL COMMENT '操作日期:日期，发生冻结，解冻的日期。',
  `oper_ym` varchar(6) NULL COMMENT '操作年月:年月，发生冻结，解冻的年月。',
  `freeze_type` varchar(8) NULL COMMENT '操作类型：冻结，解冻',
  `remark` varchar(256) NULL COMMENT '备注',
  `update_user` varchar(32) NULL,
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_prepay_shift` (
  `id` bigint(20) NOT NULL COMMENT '预收余额转移标识:本实体记录唯一标识，产生规则为流水号',
  `app_no` varchar(32) NULL COMMENT '申请编号',
  `cons_no` varchar(32) NULL COMMENT '用户编号:用户编号，用于描述属性归属，选自用电客户用户编号。',
  `org_no` varchar(32) NULL COMMENT '供电单位编号',
  `prepay_code` varchar(8) NULL COMMENT '预收类型,码表prepayCode',
  `app_emp_no` varchar(32) NULL COMMENT '申请人员',
  `app_date` datetime NULL COMMENT '申请日期',
  `remark` varchar(256) NULL COMMENT '申请原因',
  `rela_cons_no` varchar(32) NULL COMMENT '转入用户编号',
  `rela_org_no` varchar(32) NULL COMMENT '转入供电单位编号',
  `rela_prepay_code` varchar(8) NULL COMMENT '转入预收类型,码表prepayCode',
  `app_amt` decimal(18,2) NOT NULL COMMENT '转入金额，默认0',
  `effect_flag` varchar(8) NULL COMMENT '生效标志,默认''01',
  `status_code` varchar(8) NULL COMMENT '状态标志,默认''01''',
  `rcved_date` varchar(8) NULL COMMENT '实收日期',
  `acct_no` varchar(32) NULL COMMENT '记账编号，触发会计事务制作会计分录时，用于获取费用金额。',
  `update_user` varchar(32) NULL,
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `directory` varchar(256) NULL COMMENT '附件存储目录：fileID+fileName',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_rcvbl_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `calc_id` bigint(20) NULL COMMENT '电费计算标识，来源于电费计算过程',
  `amt_type` varchar(8) NULL COMMENT '按产生应收的来源分类，包括正常电费、退补电费、分次划拨等。',
  `rcvbl_ym` mediumint(6) NOT NULL COMMENT '应收年月，表示电费、业务费等应收发生费用的年月。',
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号。',
  `org_no` bigint(16) NOT NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `pay_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.105收费方式分类与代码。包括
            01 电力机构
            0101 坐收
            0102 走收
            0103 自助缴费终端
            02 金融机构
            0201 代收
            0202 特约委托
            0203 代扣
            0204 自助缴费终端
            03 非金融机构
            0301 代收
            0302 充值卡
            0303 自助缴费终端',
  `t_pq` bigint(16) NULL COMMENT '表示实体属性总电量。',
  `rcvbl_amt` decimal(18,2) NULL COMMENT '应收金额:表示实体属性应收金额，如用电费、违约等业务产生的用电客户的费用。',
  `rcved_amt` decimal(18,2) NULL COMMENT '实收金额:表示实体属性实收金额，如用电费、违约等业务产生的用电客户的费用，由实收记录累加而来。',
  `status_code` varchar(8) NULL COMMENT '费用收取过程的状态，包括非锁定、锁定(代扣在途)、锁定(走收在途)、锁定(托收在途)。',
  `settle_flag` varchar(8) NULL COMMENT '电费结清的标志：欠费、部分结清、全部结清、坏账核销。',
  `penalty_bgn_date` date NULL COMMENT '违约金起算日期，用于计算违约金时使用。',
  `rcvbl_inprice_amt` decimal(18,2) NULL COMMENT '应收价内电费:价内电费，包括：目录电度电费、基本电费、功率因素调整电费之和。',
  `rcvbl_pl_amt` decimal(18,2) NULL COMMENT '应收代征电费:代征电费，包括三峡、城附、农网基金等之和。',
  `rcved_in_price_amt` decimal(18,2) NULL COMMENT '实收价内电费:实收价内电费，包括：目录电度电费、基本电费、功率因素调整电费之和。',
  `rcved_pl_amt` decimal(18,2) NULL COMMENT '实收代征电费:实收代征电费，包括三峡、城附、农网基金等之和。',
  `rcvbl_penalty` decimal(18,2) NULL COMMENT '应收违约金:应收违约金，根据欠费金额及收费日期计算出的违约金总额。',
  `rcved_penalty` decimal(18,2) NULL COMMENT '实收违约金:本笔应收电费实际收回的违约金总额。',
  `risk_level_code` varchar(8) NULL COMMENT '默认为低风险，风险基本的定义引用客户关系业务类的关于客户电费回收风险的定义。',
  `release_date` varchar(8) NULL COMMENT '描述电费发行日期',
  `acct_no` varchar(32) NULL,
  `owe_amt` decimal(18,2) NULL COMMENT '用户最后一次销账前实收电费金额',
  `lock_date` date NULL COMMENT '用于记录费用被锁定日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `period_num` varchar(8) NULL,
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类',
  `opr_id` varchar(48) NULL COMMENT '操作批号',
  `remind_sect_no` varchar(48) NULL COMMENT '催费段编号',
  `sent_num` int(5) NULL COMMENT '发送次数',
  `last_chg` double(18,2) NULL COMMENT '上次调尾',
  `this_chg` double(18,2) NULL COMMENT '本次调尾',
  `relate_no` bigint(16) NULL COMMENT '关联编号',
  `bank_code` varchar(24) NULL COMMENT '银行代码：  客户提供的扣款银行的代码',
  `bank_acct` varchar(96) NULL COMMENT '银行账号：  客户提供的扣款银行的帐号',
  `split_num` int(2) NULL COMMENT '拆分次数',
  `sp_id` bigint(16) NULL COMMENT '售电点标识',
  `initiate_date` datetime NULL COMMENT '发起日期:在途收费的发起日期',
  `acct_name` varchar(256) NULL COMMENT '账户名称',
  `mr_sn` int(5) NULL COMMENT '抄表顺序号',
  `agreement_id` bigint(16) NULL COMMENT '托收协议号',
  `stat_no` varchar(16) NULL COMMENT '浙江专用记账批号,用来锁定已生成凭证且发送财务的数据',
  `card_type` varchar(8) NULL COMMENT '表示卡表类型: 01:正常欠费 02:单费率卡表 03:复费率卡表 04:网络卡表',
  `check_status` varchar(8) NULL COMMENT '审核发状态:用来表示托收代扣等的发审核状态,空值为未处理,01:已审核,02:已发送',
  `check_emp_no` varchar(16) NULL COMMENT '审核人员:记录审核的人员',
  `check_date` varchar(8) NULL COMMENT '审核时间;记录审核的时间',
  `file_name` varchar(32) NULL COMMENT '托收代扣文件名',
  `cons_sort_code` varchar(8) NULL COMMENT '用户分类:用户一种常用的分类方式，方便用户的管理01 高压，02 低压非居民，03 低压居民',
  `gp_code` varchar(8) NULL COMMENT '抄表期数',
  `mr_day` int(5) NULL COMMENT '抄表例日:抄表例日值：用代码表示，根据抄表例日的配置范围进行选取，如：1-30、月末零点、每日等。',
  `defer_type` varchar(8) NULL COMMENT '暂缓方式:暂缓方式如：全缓、部分缓交，定收',
  `defer_amt` double(18,2) NULL COMMENT '暂缓金额:暂缓金额',
  `effec_date` varchar(8) NULL COMMENT '违约金暂缓有效截止日期',
  `transit_penalty` double(18,2) NULL COMMENT '在途违约金',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。后付费用户选择03，费控用户选择01或是04，默认选01',
  `this_cont_amt` double(18,2) NULL COMMENT '优惠电费',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_rcvbl_flow_arc` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `calc_id` bigint(20) NULL COMMENT '电费计算标识，来源于电费计算过程',
  `amt_type` varchar(8) NULL COMMENT '按产生应收的来源分类，包括正常电费、退补电费、分次划拨等。',
  `rcvbl_ym` mediumint(6) NOT NULL COMMENT '应收年月，表示电费、业务费等应收发生费用的年月。',
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号。',
  `org_no` varchar(32) NULL,
  `pay_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.105收费方式分类与代码。包括
            01 电力机构
            0101 坐收
            0102 走收
            0103 自助缴费终端
            02 金融机构
            0201 代收
            0202 特约委托
            0203 代扣
            0204 自助缴费终端
            03 非金融机构
            0301 代收
            0302 充值卡
            0303 自助缴费终端',
  `t_pq` bigint(16) NULL COMMENT '表示实体属性总电量。',
  `rcvbl_amt` decimal(18,2) NULL COMMENT '应收金额:表示实体属性应收金额，如用电费、违约等业务产生的用电客户的费用。',
  `rcved_amt` decimal(18,2) NULL COMMENT '实收金额:表示实体属性实收金额，如用电费、违约等业务产生的用电客户的费用，由实收记录累加而来。',
  `status_code` varchar(8) NULL COMMENT '费用收取过程的状态，包括非锁定、锁定(代扣在途)、锁定(走收在途)、锁定(托收在途)。',
  `settle_flag` varchar(8) NULL COMMENT '电费结清的标志：欠费、部分结清、全部结清、坏账核销。',
  `penalty_bgn_date` datetime NULL COMMENT '违约金起算日期，用于计算违约金时使用。',
  `rcvbl_inprice_amt` decimal(18,2) NULL COMMENT '应收价内电费:价内电费，包括：目录电度电费、基本电费、功率因素调整电费之和。',
  `rcvbl_pl_amt` decimal(18,2) NULL COMMENT '应收代征电费:代征电费，包括三峡、城附、农网基金等之和。',
  `rcved_in_price_amt` decimal(18,2) NULL COMMENT '实收价内电费:实收价内电费，包括：目录电度电费、基本电费、功率因素调整电费之和。',
  `rcved_pl_amt` decimal(18,2) NULL COMMENT '实收代征电费:实收代征电费，包括三峡、城附、农网基金等之和。',
  `rcvbl_penalty` decimal(18,2) NULL COMMENT '应收违约金:应收违约金，根据欠费金额及收费日期计算出的违约金总额。',
  `rcved_penalty` decimal(18,2) NULL COMMENT '实收违约金:本笔应收电费实际收回的违约金总额。',
  `risk_level_code` varchar(8) NULL COMMENT '默认为低风险，风险基本的定义引用客户关系业务类的关于客户电费回收风险的定义。',
  `release_date` varchar(8) NULL COMMENT '描述电费发行日期',
  `acct_no` varchar(32) NULL,
  `owe_amt` decimal(18,2) NULL COMMENT '用户最后一次销账前实收电费金额',
  `lock_date` date NULL COMMENT '用于记录费用被锁定日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类',
  `opr_id` varchar(48) NULL,
  `sp_id` bigint(16) NULL COMMENT '受电点标识',
  `agreement_id` bigint(16) NULL COMMENT '托收协议号',
  `remind_sect_no` varchar(48) NULL COMMENT 'null',
  `sent_num` int(5) NULL COMMENT 'null',
  `last_chg` double(18,2) NULL COMMENT 'null',
  `this_chg` double(18,2) NULL COMMENT 'null',
  `relate_no` bigint(16) NULL COMMENT 'null',
  `bank_code` varchar(24) NULL COMMENT '银行代码：  客户提供的扣款银行的代码',
  `bank_acct` varchar(96) NULL COMMENT '银行账号：  客户提供的扣款银行的帐号',
  `period_num` int(1) NULL COMMENT '期数',
  `split_num` int(2) NULL COMMENT '拆分次数',
  `initiate_date` datetime NULL COMMENT '发起日期:在途收费的发起日期',
  `acct_name` varchar(256) NULL COMMENT '账户名称',
  `mr_sn` int(5) NULL COMMENT '抄表顺序号',
  `stat_no` varchar(16) NULL COMMENT '浙江专用记账批号,用来锁定已生成凭证且发送财务的数据',
  `card_type` varchar(32) NULL COMMENT '表示卡表类型: 01:正常欠费 02:单费率卡表 03:复费率卡表 04:网络卡表',
  `check_status` varchar(32) NULL COMMENT '审核发状态:用来表示托收代扣等的发审核状态,空值为未处理,01:已审核,02:已发送',
  `check_emp_no` varchar(64) NULL COMMENT '审核人员:记录审核的人员',
  `check_date` varchar(32) NULL COMMENT '审核时间;记录审核的时间',
  `file_name` varchar(128) NULL COMMENT 'null',
  `cons_sort_code` varchar(32) NULL COMMENT '用户分类:用户一种常用的分类方式，方便用户的管理',
  `gp_code` varchar(8) NULL COMMENT '抄表期数',
  `mr_day` int(5) NULL COMMENT '抄表例日:抄表例日值：用代码表示，根据抄表例日的配置范围进行选取，如：1-30、月末零点、每日等。',
  `defer_type` varchar(8) NULL COMMENT '暂缓方式:暂缓方式如：全缓、部分缓交，定收',
  `defer_amt` double(18,2) NULL COMMENT '暂缓金额:暂缓金额',
  `effec_date` varchar(8) NULL COMMENT '违约金暂缓有效截止日期',
  `transit_penalty` double(18,2) NULL COMMENT '在途违约金',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。后付费用户选择03，费控用户选择01或是04，默认选01',
  `this_cont_amt` double(18,2) NULL COMMENT '优惠电费',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_rcvbl_pl_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `rcvbl_amt_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `pl_amt` decimal(18,2) NULL COMMENT '代征金额:代征电费金额。',
  `item_code` varchar(8) NULL COMMENT '用于描述属性归属，引用国家电网公司营销管理代码类集:5110.25  代收费用项目分类与代码',
  `rcved_amt` decimal(18,2) NULL COMMENT '实收代征电费金额:实收代征电费金额。',
  `acct_no` varchar(32) NULL,
  `org_no` varchar(32) NULL,
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `rcvbl_ym` mediumint(6) NOT NULL COMMENT '应收年月',
  `pl_sort_code` varchar(4) NULL COMMENT '分类，0或者空是代征，1上网环节线损费，2 系统运行费，3其他，（2和3一起展示）',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_rcvbl_pl_flow_arc` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `rcvbl_amt_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `pl_amt` decimal(18,2) NULL COMMENT '代征金额:代征电费金额。',
  `item_code` varchar(8) NULL COMMENT '用于描述属性归属，引用国家电网公司营销管理代码类集:5110.25  代收费用项目分类与代码',
  `rcved_amt` decimal(18,2) NULL COMMENT '实收代征电费金额:实收代征电费金额。',
  `acct_no` varchar(32) NULL,
  `org_no` varchar(32) NOT NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `rcvbl_ym` mediumint(6) NOT NULL COMMENT '应收年月',
  `pl_sort_code` varchar(4) NULL COMMENT '分类，0或者空是代征，1上网环节线损费，2 系统运行费，3其他，（2和3一起展示）',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_rcved_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `rcvbl_amt_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `charge_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `org_no` varchar(32) NOT NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号。',
  `rcved_date` date NULL COMMENT '实收日期',
  `this_rcved_amt` decimal(18,2) NULL COMMENT '本次实收电费。',
  `this_in_price_amt` decimal(18,2) NULL COMMENT '本次实收价内电费。',
  `this_pl_amt` decimal(18,2) NULL COMMENT '本次实收代征电费。',
  `this_penalty` decimal(18,2) NULL COMMENT '本次实收违约金。',
  `acct_no` varchar(32) NULL COMMENT '记账编号，触发会计事务制作会计分录时，用于获取费用金额。',
  `rcved_ym` mediumint(6) NOT NULL COMMENT '实收年月',
  `owe_amt` decimal(18,2) NULL COMMENT '销账前用户实收电费金额',
  `note_id` varchar(32) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `rcvbl_ym` varchar(6) NULL COMMENT '表示电费应收发生费用的年月。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `settle_flag` varchar(8) NULL COMMENT '电费结清的标志：欠费、部分结清、全部结清、坏账核销。',
  `amt_type` varchar(8) NULL COMMENT '按产生应收的来源分类，包括正常电费、退补电费、分次划拨等。',
  `rcvbl_penalty` decimal(18,2) NULL COMMENT '应收违约金',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `remind_sect_no` varchar(48) NULL COMMENT '催费段编号',
  `card_type` varchar(8) NULL COMMENT '表示卡表类型: 01:正常欠费 02:单费率卡表 03:复费率卡表 04:网络卡表',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_rcved_pl_flow` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `rcved_amt_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `rcved_ym` mediumint(6) NOT NULL COMMENT '实收年月。',
  `item_code` varchar(8) NULL COMMENT '用于描述属性归属，引用国家电网公司营销管理代码类集:5110.25  代收费用项目分类与代码',
  `pl_amt` decimal(18,2) NULL COMMENT '代征金额:代征电费金额。',
  `acct_no` varchar(32) NULL,
  `org_no` varchar(32) NOT NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `pl_sort_code` varchar(4) NULL COMMENT '分类，0或者空是代征，1上网环节线损费，2 系统运行费，3其他，（2和3一起展示）',
  PRIMARY KEY (`id`, `rcved_ym`, `org_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_refund` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `charge_id` bigint(20) NULL COMMENT '收费记录标示流水号',
  `app_no` varchar(32) NULL COMMENT '申请编号',
  `cert_no` varchar(32) NULL COMMENT '证件号码，用于描述属性归属，选自用电客户证件号码',
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号',
  `applicant_no` varchar(32) NULL COMMENT '退费申请人员，同操作员',
  `app_date` datetime NULL COMMENT '申请日期。',
  `app_refund_amt` decimal(18,2) NULL COMMENT '申请退款金额:申请退款金额。',
  `reason` varchar(256) NULL COMMENT '退费原因',
  `type_code` varchar(8) NULL COMMENT '退费类型：错收电费退费、预收电费退费、错收业务费退费',
  `appr_amt` decimal(18,2) NULL COMMENT '退费审批金额:退费审批金额，实际审批可退款金额。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `effect_flag` varchar(8) NULL COMMENT '生效标志：0失效 1生效',
  `status_code` varchar(8) NULL COMMENT '地电退费状态：01：申请状态；02：文本生成在途；03：退费成功；04：退费不成功；',
  `refund_status` varchar(8) NULL COMMENT '退费状态：01：申请状态；02：退费审批；03：退费成功；04：退费不成功；',
  `pay_mode` varchar(16) NULL COMMENT '缴费方式',
  `settle_mode` varchar(16) NULL COMMENT '结算方式',
  `bank_code` varchar(16) NULL COMMENT '银行代码',
  `bank_acct` varchar(32) NULL COMMENT '银行账户',
  `refund_date` varchar(8) NULL COMMENT '退费日期',
  `relate_id` bigint(16) NULL COMMENT '预收ID/电费ID/业务费ID',
  `acct_no` varchar(32) NULL,
  `acct_name` varchar(256) NULL COMMENT '用户账户名称',
  `prepay_type` varchar(8) NULL COMMENT '预收来源类型,为浙江区分预收来源使用',
  `org_no` varchar(16) NULL COMMENT '用户管理单位',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_refund_app` (
  `id` bigint(20) NOT NULL COMMENT '主键',
  `app_no` varchar(32) NULL COMMENT '工单编号',
  `cons_name` varchar(128) NULL COMMENT '用户名称',
  `cons_no` varchar(32) NULL COMMENT '用户编号',
  `type_code` varchar(8) NULL COMMENT '退费类型 和m_a_refund表一致',
  `source_type` varchar(8) NULL COMMENT '来源类型  01 批量销户发起  02 单户销户发起  03 通过菜单发起',
  `refund_count` int(11) NULL COMMENT '总退费笔数',
  `refund_amt` decimal(18,2) NULL COMMENT '总退费金额',
  `create_time` datetime NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` datetime NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新人',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_retri_info` (
  `id` bigint(20) NOT NULL COMMENT '主键ID',
  `cons_no` varchar(16) NULL COMMENT '用户编号',
  `amt_ym` varchar(6) NULL COMMENT '退补年月',
  `org_no` varchar(32) NULL COMMENT '组织机构',
  `deal_flag` int(11) NULL COMMENT '处理标记,0未处理，1已处理',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新人',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_transit` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `transit_no` varchar(32) NULL COMMENT '收费在途明细的关联批号，引用自在途明细',
  `transit_name` varchar(256) NULL COMMENT '收费在途名称，自定义名称：如工行第3期代扣在途、张三200712第三抄表段走收在途等。',
  `pay_mode` varchar(8) NULL COMMENT '在途缴费方式，引用引用国家电网公司营销管理代码类集:5110.105 收费方式分类与代码：托收、代扣、走收。',
  `transit_num` int(11) NULL COMMENT '在途总笔数，收费在途明细的总和。',
  `t_amt` decimal(18,2) NULL COMMENT '在途总金额:在途总金额，收费在途明细中应收总和。',
  `t_rcved_num` int(11) NULL COMMENT '在途收费明细中收回成功的总笔数。',
  `t_rcved_amt` decimal(18,2) NULL COMMENT '在途收回总金额:在途收费明细中收回成功的总金额。',
  `pd_file_name` varchar(256) NULL COMMENT '代扣文件名称，代扣接口标准约定的文件名格式。',
  `deduct_file_name` varchar(256) NULL COMMENT '代扣文件名称，返回在途收费文件时按照代扣接口标准制定。',
  `bank_code` varchar(8) NULL COMMENT '代扣、电子托收的银行',
  `transit_status` varchar(8) NULL COMMENT '数据在途状态，如：数据已经生成、已经处理完毕、走收在途等。',
  `tg_id` bigint(20) NULL COMMENT '用电客户所属台区，用于描述属性归属',
  `mr_sect_no` varchar(32) NULL COMMENT '用电客户所属抄表段，用于描述属性归属',
  `org_no` varchar(32) NULL COMMENT '用电客户所属的供电所，用于描述属性归属。',
  `initiator_no` varchar(32) NULL COMMENT '在途收费的发起人员',
  `initiate_date` datetime NULL COMMENT '在途收费的发起日期',
  `entry_emp_no` varchar(32) NULL COMMENT '在途收费入账人员',
  `entry_date` datetime NULL COMMENT '在途收费入账日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `transit_id` bigint(20) NULL COMMENT '收费在途标识:本实体记录唯一标识，产生规则为流水号',
  `use_emp_no` varchar(32) NULL COMMENT '领用人',
  `use_date` datetime NULL COMMENT '领用时间',
  `remind_sect_no` varchar(16) NULL COMMENT '催费段编号',
  `ischg` varchar(4) NULL COMMENT '是否调尾:01 否;02 是',
  `conf_id` bigint(16) NULL COMMENT '银行帐号标识',
  `get_file_date` date NULL COMMENT '银行文本获取时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_a_transit_det` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `rcvbl_amt_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `charge_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `transit_id` bigint(20) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `note_id` varchar(32) NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `org_no` varchar(32) NULL,
  `cons_no` varchar(16) NULL COMMENT '用户编号，用于描述属性归属，选自用电客户用户编号。',
  `transit_ym` mediumint(6) NULL COMMENT '在途年月',
  `transit_amt` decimal(18,2) NULL COMMENT '在途电费金额:在途电费金额＝应收记录欠费金额。',
  `transit_penalty` decimal(18,2) NULL COMMENT '在途违约金:在途违约金＝发送在途时产生的违约金。',
  `transit_last_chg` decimal(18,2) NULL COMMENT '在途上次调尾:发送在途时上次调尾金额。',
  `transit_this_chg` decimal(18,2) NULL COMMENT '在途本次调尾:生成在途时产生的本次调尾金额。',
  `t_transit_amt` decimal(18,2) NULL COMMENT '在途应收合计金额:发送在途时的欠费与违约金的合计值。',
  `rcved_amt` decimal(18,2) NULL COMMENT '实际收款金额:在途返回时，实际收到金额。',
  `rcved_status_code` varchar(8) NULL COMMENT '在途实际收款情况：全额入账，部分入账， 余额不足，无此帐号、账号销户 、非结算帐户不能扣款、托收成功、托收失败、走收成功、走收失败、走收票据退还。',
  `bank_code` varchar(8) NULL COMMENT '代扣、电子托收的银行',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `det_id` bigint(20) NULL COMMENT '在途电费明细标识:本实体记录唯一标识，产生规则为流水号',
  `bank_serial` varchar(96) NULL COMMENT '银行交易流水号',
  `old_bank_serial` varchar(96) NULL COMMENT '代扣冲正原银行交易流水号',
  `agreement_id` varchar(16) NULL COMMENT '托收协议标识',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号',
  `rcvbl_ym` varchar(6) NULL COMMENT '应收年月',
  `tmp_col3` bigint(16) NULL COMMENT 'null',
  `remark` varchar(256) NULL COMMENT '备注',
  `oper_date` varchar(8) NULL COMMENT '操作日期',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_acct` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `cust_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NULL COMMENT '用户标识',
  `pay_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.105收费方式分类与代码。包括
            01 电力机构
            0101 坐收
            0102 走收
            0103 自助缴费终端
            02 金融机构
            0201 代收
            0202 特约委托
            0203 代扣
            0204 自助缴费终端
            03 非金融机构
            0301 代收
            0302 充值卡
            0303 自助缴费终端',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bank_acct` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `c_a_acct_id` bigint(20) NULL COMMENT '本实体记录的唯一标识',
  `pay_prio_code` int(11) NULL COMMENT '银行代扣时候的轮扣优先级，数字越小代表优先级越高，如 1，2，3,则默认是1最优先扣，依次是2，3',
  `bank_code` varchar(8) NULL COMMENT '客户提供的扣款银行的代码',
  `bank_acct` varchar(32) NULL COMMENT '客户提供的扣款银行的帐号',
  `acct_name` varchar(256) NULL COMMENT '客户提供的银行扣款帐户名称',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `bank_acct_type` varchar(8) NULL COMMENT '账户类型',
  `org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `agreement_id` bigint(16) NULL COMMENT '托收协议标识',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bf_bill_para` (
  `id` bigint(20) NOT NULL COMMENT '计量点计费参数变更实体的内部唯一标识',
  `cons_id` bigint(20) NULL COMMENT '用电客户内部标识',
  `sp_id` bigint(20) NULL COMMENT '受电点ID',
  `tariff_id` bigint(20) NULL COMMENT '客户电价ID，内部标识号',
  `meas_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.33电能计量方式代码（1高供高计、2高供低计、3低供低计）',
  `chg_desc` varchar(8) NULL COMMENT '定价策略变更说明，新增，保留，变更，取消',
  `chg_date` datetime NULL COMMENT '定价策略变更日期',
  `calc_id` bigint(20) NULL COMMENT '标识为计算某一笔电费时已经处理过，归档程序已经产生实体信息但计费程序未处理的填"无"',
  `gp_calc_id` bigint(20) NULL COMMENT '标识为计算某一笔分次结算时已经处理过，归档程序已经产生信息实体但未处理的填"无"，非分次结算用户，此属性无用',
  `mp_id` bigint(20) NULL COMMENT '客户计量点标识',
  `calc_mode` varchar(8) NULL COMMENT '计量点不具备装备条件，则计费时确定为是定量或者定比或按日协定
             引用国家电网公司营销管理代码类集:5110..21 电量计算方式代码，其值通常为实抄（装表计量）、定比、 定量、按日协定',
  `mp_level` int(11) NULL COMMENT '用于描述计量点在客户计费计量点间的所处联接层次，客户的顶级计量点则计量点级数为1，次级计量点（业务上称为分表或子表）级数为2，依次类推',
  `fqr_value` double(14,6) NULL COMMENT '定量定比值:定量定比值，与电量计算方式代码配合使用：计量点类型为定量、或按日协定时，此值为大于1的整数，计量点类型为定比时，此值为大于0的小于1的小数，计量点类型为实表时，此值无效，统一为0',
  `fr_deduct_flag` varchar(8) NULL COMMENT '当定比比例定在主表和分表的电量差值时，定比抄见电量是定比值乘以主表和分表的电量差值，定比扣减标志用于描述计算该差值时是否需要扣除此计量点的抄见电量。',
  `deduct_order` int(11) NULL COMMENT '需求中下列情况不需要使用此属性值：
            主表下存在多个同级分表，主表扣减分表电量的扣减顺序为：
            1)	首先扣减被转供户的电量
            2)	其次扣减实抄分表电量
            3)	再次扣减定比定量电量
            此属性用于描述多个相同计量点类型的计量点运算顺序，例如多个定量值，则应指定定量间的顺序，计算主表的实际电量根据顺序扣除分计量点的电量。',
  `tl_share_flag` varchar(8) NULL COMMENT '计量点是否分摊变压器损耗，当为否时，计量点不参与变损电量分摊',
  `ll_share_flag` varchar(8) NULL COMMENT '计量点是否分摊线损，当为否时，计量点不参与专线线损电量分摊，其值为：是、否',
  `tl_bill_flag` varchar(8) NULL COMMENT '计量点分摊的变损是否计费，当计量点参与变损分摊但不计费时，实际是供电企业承担了这些计量点的分摊变损，值为：是、否',
  `ll_bill_flag` varchar(8) NULL COMMENT '计量点分摊的线损是否计费，当计量点参与线损分摊但不计费时，实际是供电企业承担了这些计量点的分摊线损,主要值：是、否',
  `ll_calc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.34 线损计算方式分类与代码
            定量、定比，与有功线损计算值配合使用,',
  `ap_ll_value` double(12,4) NULL COMMENT '有功线损计算值:当计量点按定量或定比计算有功线损时，使用此属性。有功线损计算方式为定量时，则此值需为大于1的整数，为定比时此值为大于0小于1的小数，其他有功线损计算方式此值无效，统一填写0',
  `rp_ll_value` double(12,4) NULL COMMENT '无功线损计算值:当计量点按定量或定比计算无功线损时，使用此属性。按定量计算则此值需为大于1的整数，按定比值时此值为大于0小于1的小数',
  `mp_cap` double(16,6) NULL COMMENT '计量点容量:客户计量点的用电容量，通常用于客户总用电量为零时，则按照此容量值占应分摊计量点容量的比例进行分摊变损线损损耗',
  `ll_share_value` double(12,4) NULL COMMENT '线损分摊协议值:主要用于按协议值分摊线损，当多个计量点分摊线损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的线损为总线损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `tl_share_value` double(12,4) NULL COMMENT '变损分摊协议值:主要用于按协议值分摊变损,当多个计量点分摊变损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的变损为总变损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `pt_ap_loss` bigint(20) NULL COMMENT '对计量点加的pt有功损耗',
  `pt_rp_loss` bigint(20) NULL COMMENT '对计量点加的pt无功损耗',
  `app_no` varchar(16) NULL COMMENT '工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `tg_id` bigint(20) NULL COMMENT '供电路径上台区的标识，用于客户变更台区时变更前后电量、电费能够分开。如果所表示的电源的电源类型是公变或共用专变，则台区标识必须选择，且变电站标识和线路标识不能选择，其相关的变电站和线路连接情况查询电网域相关实体关系。',
  `line_id` bigint(20) NULL COMMENT '供电路径上线路的标识，用于客户变更线路时变更前后电量、电费能够分开',
  `ym` char(6) NULL COMMENT '电费年月（更新电费计算标识的同时填写电费年月），方便清除历史数据到历史表中',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `chg_type` varchar(8) NULL COMMENT '变更分类：用于区分普通表与智能表，抄表结算与购电结算等不同种类的变更',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bf_bill_rela` (
  `id` bigint(20) NOT NULL COMMENT '计费关系变更实体的内部唯一标识',
  `cons_id` bigint(20) NULL COMMENT '用电客户内部标识',
  `chg_desc` varchar(8) NULL COMMENT '定价策略变更说明，新增，保留，变更，取消',
  `chg_date` datetime NULL COMMENT '定价策略变更日期',
  `calc_id` bigint(20) NULL COMMENT '标识为计算某一笔电费时已经处理过，归档程序已经产生实体信息但计费程序未处理的填"无"',
  `gp_calc_id` bigint(20) NULL COMMENT '标识为计算某一笔分次结算时已经处理过，归档程序已经产生信息实体但未处理的填"无"，非分次结算用户，此属性无用',
  `rela_id` bigint(20) NULL COMMENT '计量点关系标识',
  `rela_sort_code` varchar(8) NULL COMMENT '此属性需要与相关计量点标识配合使用。其中描述主分、转供关系时，相关计量点标识为上级计量点的标识,描述此计量点上级。描述转供关系时，相关的计量点属于不同的用电客户。可通过扩充代码，实现相加、相减、参考、楼梯照明分摊等运算关系。',
  `mp_id` bigint(20) NULL COMMENT '客户计量点标识',
  `rela_mp_id` bigint(20) NULL COMMENT '相关计量点标识',
  `rela_ratio` double(12,4) NULL COMMENT '关系比例值:根据计量点间的关系（如相加、相减）进行计算计量点的实际电量时，可指定相关计量点参与运算的比例',
  `mp_direction_code` varchar(8) NULL COMMENT '根据计量点间的关系（如相加、相减）进行计算计量点的实际电量时，可指定相关计量点参与运算的计量方向，如使用正向电量或反向电量参与运算',
  `app_no` varchar(16) NULL COMMENT '工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `ym` varchar(6) NULL COMMENT '电费年月（更新电费计算标识的同时填写电费年月），方便清除历史数据到历史表中',
  `chg_type` varchar(8) NULL COMMENT '变更分类：用于区分普通表与智能表，抄表结算与购电结算等不同种类的变更',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bf_c_cons` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NOT NULL COMMENT 'm_c_cons.cons_id',
  `vat_id` bigint(20) NULL COMMENT '增值税的唯一标识，产生规则为流水号',
  `cust_id` bigint(20) NULL COMMENT '客户的唯一标识，产生规则为流水号',
  `cons_no` varchar(16) NULL COMMENT '用电客户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `cons_name` varchar(256) NULL COMMENT '用户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `cust_query_no` varchar(32) NULL COMMENT '存储客户提供的自己熟悉的一串标识码，客户通过各种服务渠道可以通过这个查询号来查询自己用电的信息，如客户有多个用电地址，可提供不同的查询号',
  `tmp_pay_rela_no` varchar(16) NULL COMMENT '方便收费操作，用户间建立的松散的缴费关系的标识，可根据此编号缴费，系统显示该编号的所有客户欠费记录，但用户间不能互相共用余额',
  `orgn_cons_no` varchar(16) NULL COMMENT '原用户编号，用于系统升级的时候用户编号重新编号可以在一段时间内继续使用原用户编号查询用户信息',
  `cons_sort_code` varchar(8) NULL COMMENT '用户一种常用的分类方式，方便用户的管理
            01 高压，02 低压非居民，03 低压居民',
  `elec_addr` varchar(256) NULL COMMENT '用电客户的用电地址',
  `trade_code` varchar(8) NULL COMMENT '用电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `contract_cap` double(16,6) NULL COMMENT '合同容量:合同约定的本用户的容量',
  `run_cap` double(16,6) NULL COMMENT '运行容量:用电客户正在使用的合同容量，如暂停客户，在暂停期间其运行容量等于合同容量减去已暂停的容量',
  `shift_no` varchar(8) NULL COMMENT '用电客户的生产班次分类
            引用国家电网公司营销管理代码类集:5110.6用电客户生产班次代码
            单班，二班，三班，连续生产',
  `lode_attr_code` varchar(8) NULL COMMENT '负荷的重要程度分类
            引用国家电网公司营销管理代码类集:5110.44负荷类别分类与代码
            一类，二类，三类',
  `volt_code` varchar(8) NULL COMMENT '用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `hec_industry_code` varchar(8) NULL COMMENT '依据国家最新的高耗能行业划分',
  `holiday` varchar(32) NULL COMMENT '周休日通过数字连续表示周休哪几天，类似于飞机航班日期表示，如1.2.3,表示星期一星期二和星期三休息。',
  `build_date` datetime NULL COMMENT '电子用户档案的首次建立日期',
  `ps_date` datetime NULL COMMENT '用户的首次送电日期',
  `cancel_date` datetime NULL COMMENT '销户业务信息归档的日期',
  `due_date` datetime NULL COMMENT '临时用电客户约定的用电到期日期',
  `notify_mode` varchar(30) NULL COMMENT '用户每月电费的通知方式,引用国家电网公司营销管理代码类集:5110.57催费方式分类与代码:短信，通知单，电话，传真，E-MAIL等',
  `settle_mode` varchar(8) NULL COMMENT '用于区分是否分期结算
            01 分期结算，02 抄表结算',
  `status_code` varchar(8) NULL COMMENT '用电客户的状态说明，说明客户是否处于业扩变更中或已销户
            引用国家电网公司营销管理代码类集:5110.9 客户状态标志代码
            正常用电客户，当前新装客户，当前变更客户，已销户客户',
  `org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `rrio_code` varchar(8) NULL COMMENT '客户重要性等级：特级、一级、二级',
  `chk_cycle` int(11) NULL COMMENT '检查周期(单位：月)：用于存放客户检查周期信息，便于周期检查计划制定时，获取参数。',
  `last_chk_date` datetime NULL COMMENT '上次检查日期：用于存放客户上次检查日期，默认为客户的开户日期。',
  `checker_no` varchar(16) NULL COMMENT '人员编号：分管检查人员的人员编号。',
  `poweroff_code` varchar(8) NULL COMMENT '停电标志：01 已停电  02 未停电，反映客户当前是否处于停电状态',
  `transfer_code` varchar(8) NULL COMMENT '标识客户是否是转供相关客户，如果涉及转供，是属于转供户还是被转供户
            引用国家电网公司营销管理代码类集:5110.35 转供标志分类与代码
            无转供，转供户，被转供户',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段标识,用于表示用电客户所属的抄表段',
  `note_type_code` varchar(8) NULL COMMENT '用电客户每月电费默认打印的票据类型
            引用国家电网公司营销管理代码类集:5110.107票据类型
            普通发票，增值税发票，收据，无',
  `tmp_flag` varchar(8) NULL COMMENT '表示是否是临时用电的用电客户，且属于哪种临时用电
            01 装表临时用电，02 无表临时用电，03 非临时用电',
  `tmp_trade_code` varchar(8) NULL COMMENT '临时用电用户分类(为营商环境添加),01铁路、02公路、03桥梁、04公园、05绿道、06轨道交通、07农业水利排灌',
  `tmp_date` datetime NULL COMMENT '临时用电用户临时用电的到期日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `cons_market_type` varchar(8) NULL COMMENT '用户市场化类型：非市场化抄表段，市场化直接交易抄表段，市场化零售抄表段',
  `low_income` varchar(8) NULL COMMENT '低收入、五保用户',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `rural_cons_code` varchar(8) NULL COMMENT '用于区分是否为农网用电客户，对城乡类别进行分类编码，引用国家电网公司营销管理代码类集5110.104 处理现场分类与代码：01 城市   02 农村  03 特殊边远山区',
  `ps_volt` varchar(24) NULL COMMENT '原电压等级，已被VOLT_CODE代替，此字段暂时不删除',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。后付费用户选择03，费控用户选择01或是04，默认选01',
  `app_no` varchar(24) NULL COMMENT '业扩申请编号',
  `calc_id` bigint(20) NULL COMMENT '对应所算费结果所对应的电费记录',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bf_consprc` (
  `id` bigint(20) NOT NULL COMMENT '变更前用户电价标识',
  `cons_id` bigint(20) NULL COMMENT '用电客户内部标识',
  `sp_id` bigint(20) NULL COMMENT '受电点ID',
  `gp_calc_id` bigint(20) NULL COMMENT '标识为计算某一笔分次结算时已经处理过，归档程序已经产生信息实体但未处理的填"无"，非分次结算用户，此属性无用',
  `calc_id` bigint(20) NULL COMMENT '标识为计算某一笔电费时已经处理过，归档程序已经产生实体信息但计费程序未处理的填"无"',
  `chg_date` datetime NULL COMMENT '定价策略变更日期',
  `chg_desc` varchar(8) NULL COMMENT '定价策略变更说明，新增，保留，变更，取消',
  `tariff_id` bigint(20) NULL COMMENT '客户电价ID，内部标识号',
  `pf_std_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.27 功率因数考核标准代码',
  `trade_code` varchar(8) NULL COMMENT '行业类别，目前使用国民经济行业分类与代码 （GB/T 4754－2002）',
  `prc_code` varchar(16) NULL COMMENT '通常根据用户的电压等级、用电类别，选择目录电价确定电价码，编码方式同目录电价的电价码编码方式。',
  `ts_flag` varchar(8) NULL COMMENT '是否执行峰谷标志，当此标志为否时，即使用户安装分时表，执行的电价也是分时电价，计费时仍按照基准时段的单价计费',
  `fe_flag` varchar(8) NULL COMMENT '是否执行丰、平、枯水期标志，1：是，0：否',
  `app_no` varchar(16) NULL COMMENT '工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `fix_ratio` double(16,6) NULL COMMENT '固定力率:执行固定力率的用电客户的固定力率数值',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `ym` varchar(6) NULL COMMENT '电费年月（更新电费计算标识的同时填写电费年月），方便清除历史数据到历史表中',
  `chg_type` varchar(8) NULL COMMENT '变更分类：用于区分普通表与智能表，抄表结算与购电结算等不同种类的变更',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `reward_price` double(10,6) NULL COMMENT '奖励单价',
  `punish_price` double(10,6) NULL COMMENT '惩罚单价',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bf_consprc_tactic` (
  `id` bigint(20) NOT NULL COMMENT '变更前用户定价策略标识',
  `cons_id` bigint(20) NULL COMMENT '用电客户内部标识',
  `sp_id` bigint(20) NULL COMMENT '受电点ID',
  `calc_id` bigint(20) NULL COMMENT '标识为计算某一笔电费时已经处理过，归档程序已经产生实体信息但计费程序未处理的填"无"',
  `gp_calc_id` bigint(20) NULL COMMENT '标识为计算某一笔分次结算时已经处理过，归档程序已经产生信息实体但未处理的填"无"，非分次结算用户，此属性无用',
  `chg_date` datetime NULL COMMENT '定价策略变更日期',
  `chg_desc` varchar(8) NULL COMMENT '定价策略变更说明，新增，保留，变更，取消',
  `tactic_id` bigint(20) NULL COMMENT '定价策略标识',
  `type_code` varchar(8) NULL COMMENT '描述用电客户受电点的定价策略：两部制，单一制',
  `ba_calc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.29 基本电费执行方式代码，包括：0 不计算、1 按容量、2 按需量、3 按容需对比、4容需并存',
  `dmd_spec_value` double(12,4) NULL COMMENT '需量核定值:按最大需量计算基本电费时，使用需量核定值属性，按容量计算基本电费或不计算基本电费时，不使用此属性',
  `pf_eval_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.28  功率因数考核方式代码
            不考核、标准考核、只奖不罚、只罚不奖',
  `app_no` varchar(16) NULL COMMENT '工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `ym` varchar(6) NULL COMMENT '电费年月（更新电费计算标识的同时填写电费年月），方便清除历史数据到历史表中',
  `sp_cap` double(16,6) NULL COMMENT '受电点合同容量',
  `dmd_status_code` varchar(8) NULL COMMENT '需量状态：01 运行、02  停用、03 拆除、04 暂停少量用电',
  `run_status_code` varchar(8) NULL COMMENT '运行状态:01 运行、02  停用、03 拆除、04暂停少量用电',
  `chg_type` varchar(8) NULL COMMENT '变更分类：用于区分普通表与智能表，抄表结算与购电结算等不同种类的变更',
  `dmd_start_date` date NULL COMMENT '需量启用日期',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bf_meter_read` (
  `id` bigint(20) NOT NULL COMMENT '装拆读数的唯一标识',
  `mp_id` bigint(20) NULL COMMENT '计量点标识',
  `meter_id` bigint(20) NULL COMMENT '电能表的唯一标识',
  `read_type_code` varchar(8) NULL COMMENT '示数类型，引用营销标准代码集5110.75电能表示数类型分类与代码，并包括：
            需量(尖峰)
            需量(峰)
            需量(平)
            需量(谷)',
  `last_read` double(12,4) NULL COMMENT '上次示数:最近一次正常结算时的抄表读数',
  `c_reading` double(12,4) NULL COMMENT '本次示数:本次抄表读数',
  `read_digits` double(10,6) NULL COMMENT '抄表位数:电能表抄表时的位数，01 4.0、02 4.1、03 4.2、04 5.0、05 5.1、06 5.2、07 6.0、08 6.1、09 6.2、10 12.3、11 16.2、12 5.3等',
  `last_mr_date` datetime NULL COMMENT '上一次抄表的抄表日期',
  `remove_date` datetime NULL COMMENT '拆表日期',
  `reader` varchar(32) NULL COMMENT '抄表人员',
  `last_pq` bigint(20) NULL COMMENT '上一次抄表的电量',
  `excp_type_code` varchar(8) NULL COMMENT '01过零、02倒转、03正常......',
  `ir_remark` varchar(8) NULL COMMENT '01安装、02拆除、03虚拆......',
  `t_factor` double(10,2) NULL COMMENT '综合倍率:电能表综合倍率=电能表自身倍率*同一计量点下电流互感器的倍率*同一计量点下电压互感器的倍率',
  `amt_calc_id` bigint(20) NULL COMMENT '结算电费计算标识',
  `gp_calc_id` bigint(20) NULL COMMENT '分次结算电费计算标识',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `app_no` varchar(16) NULL COMMENT '工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `ym` varchar(6) NULL COMMENT '电费年月（更新电费计算标识的同时填写电费年月），方便清除历史数据到历史表中',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `usage_code` varchar(8) NULL COMMENT '用途代码:引用国家电网公司营销管理代码类集:5110.19电能计量点类型分类与代码（01售电侧结算、02台区供电考核、03线路供电考核、04指标分析、05趸售供电关口、06',
  `asset_no` varchar(32) NULL COMMENT '计量点投运日期资产编号:资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '出厂编号:厂家印制的编号',
  `meas_box` varchar(32) NULL COMMENT '计量箱号',
  `comm_no` varchar(8) NULL COMMENT '通讯规约:通讯规约：645、…',
  `ref_meter_flag` varchar(8) NULL COMMENT '标明电能表是否是参考表，包括01是、02否',
  `settle_mode` char(2) NULL COMMENT '"原电费结算方式:用于区分是否分期结算01 分期结算，02 抄表结算"',
  `chg_type` varchar(8) NULL COMMENT '变更分类：用于区分普通表与智能表，抄表结算与购电结算等不同种类的变更',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bf_mp_info` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `mp_info_id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `app_no` varchar(16) NULL COMMENT '工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `calc_id` bigint(20) NULL COMMENT '标识为计算某一笔电费时已经处理过，归档程序已经产生实体信息但计费程序未处理的填"无"',
  `mp_id` bigint(20) NULL COMMENT '关联计量点，本实体记录的唯一标识，产生规则为流水号',
  `cat_prc_code` varchar(16) NULL COMMENT '目录电价编码',
  `rela_prc_code` varchar(16) NOT NULL COMMENT '输配电价编码',
  `chg_desc` varchar(8) NULL COMMENT '01新装02变更03保留04拆除',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `cons_id` bigint(20) NULL COMMENT '用户id',
  `market_user_id` bigint(20) NULL COMMENT '市场化客户id',
  `effect_ym` varchar(6) NULL COMMENT '生效年月',
  `expiry_ym` varchar(6) NULL COMMENT '失效年月',
  `ts_flag` int(11) NULL COMMENT '是否执行峰谷',
  `user_chg_desc` varchar(256) NULL COMMENT '用户变更说明',
  `effect_date` date NULL COMMENT '用户信息生效日期',
  `expiry_date` date NULL COMMENT '用户信息失效日期',
  `settlement_type` varchar(36) NULL COMMENT '交易品种',
  `ym` varchar(6) NULL COMMENT '生效年月',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_bill_rela` (
  `id` bigint(20) NOT NULL COMMENT '计费关系标识：本实体记录的唯一标识',
  `mp_id` bigint(20) NULL COMMENT '计量点标识：容器所属的计量点唯一标识号',
  `cons_id` bigint(20) NULL COMMENT '用户标识：考虑到计费关系和用电客户关联的性能，冗余放置用户标识',
  `rela_sort_code` varchar(8) NULL COMMENT '关系分类代码：此属性需要与相关计量点标识配合使用。其中描述主分、转供关系时，相关计量点标识为上级计量点的标识。描述转供关系时，相关的计量点属于不同的用电客户。如：0 主分、1 相加、2 相减、3 参考、4 楼梯照明分摊。',
  `rela_mp_id` bigint(20) NULL COMMENT '相关计量点标识',
  `rela_ratio` double(12,4) NULL COMMENT '关系比例值:根据计量点间的关系（如相加、相减）进行计算计量点的实际电量时，可指定相关计量点参与运算的比例',
  `mp_direction_code` varchar(8) NULL COMMENT '根据计量点间的关系（如相加、相减）进行计算计量点的实际电量时，可指定相关计量点参与运算的计量方向，如正向、反向',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_cert` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `cust_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cert_type_code` varchar(8) NULL COMMENT '证件的种类
            引用GA/T 517-2004，如身份证、军人证、护照、营业执照、户口本、代码证、产权证、房卡证、台胞证、购房合同',
  `cert_name` varchar(256) NULL COMMENT '证件上的名称，如身份证上的姓名',
  `cert_no` varchar(32) NULL COMMENT '证件上的号码，如身份证号码',
  `cert_effect_date` date NULL COMMENT '证件的生效时间',
  `cert_expire_date` date NULL COMMENT '证件有效期的到期时间',
  `directory` varchar(256) NULL COMMENT '描述证件扫描件的存储路径',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `party_type` char(2) NULL COMMENT '证件所属方',
  `auth_no` varchar(32) NULL COMMENT '实人认证流水号',
  `auth_mark` varchar(2) NULL COMMENT '实人认证标识',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_cons` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `vat_id` bigint(20) NULL COMMENT '增值税的唯一标识，产生规则为流水号',
  `cust_id` bigint(20) NULL COMMENT '客户的唯一标识，产生规则为流水号',
  `cons_no` varchar(12) NULL COMMENT '用电客户的外部标识,引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `cons_name` varchar(256) NULL COMMENT '用户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `cust_query_no` varchar(32) NULL COMMENT '存储客户提供的自己熟悉的一串标识码，客户通过各种服务渠道可以通过这个查询号来查询自己用电的信息，如客户有多个用电地址，可提供不同的查询号',
  `tmp_pay_rela_no` varchar(16) NULL COMMENT '方便收费操作，用户间建立的松散的缴费关系的标识，可根据此编号缴费，系统显示该编号的所有客户欠费记录，但用户间不能互相共用余额',
  `orgn_cons_no` varchar(16) NULL COMMENT '原用户编号，用于系统升级的时候用户编号重新编号可以在一段时间内继续使用原用户编号查询用户信息',
  `cons_sort_code` varchar(8) NULL COMMENT '用户一种常用的分类方式，方便用户的管理
            01 高压，02 低压非居民，03 低压居民',
  `elec_addr` varchar(256) NULL COMMENT '用电客户的用电地址',
  `trade_code` varchar(8) NULL COMMENT '用电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `contract_cap` double(16,6) NULL COMMENT '合同容量:合同约定的本用户的容量',
  `run_cap` double(16,6) NULL COMMENT '运行容量:用电客户正在使用的合同容量，如暂停客户，在暂停期间其运行容量等于合同容量减去已暂停的容量',
  `shift_no` varchar(8) NULL COMMENT '用电客户的生产班次分类
            引用国家电网公司营销管理代码类集:5110.6用电客户生产班次代码
            单班，二班，三班，连续生产',
  `lode_attr_code` varchar(8) NULL COMMENT '负荷的重要程度分类
            引用国家电网公司营销管理代码类集:5110.44负荷类别分类与代码
            一类，二类，三类',
  `volt_code` varchar(8) NULL COMMENT '用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `hec_industry_code` varchar(8) NULL COMMENT '依据国家最新的高耗能行业划分',
  `holiday` varchar(32) NULL COMMENT '周休日通过数字连续表示周休哪几天，类似于飞机航班日期表示，如1.2.3,表示星期一星期二和星期三休息。',
  `build_date` datetime NULL COMMENT '电子用户档案的首次建立日期',
  `ps_date` datetime NULL COMMENT '用户的首次送电日期',
  `cancel_date` datetime NULL COMMENT '销户业务信息归档的日期',
  `due_date` datetime NULL COMMENT '临时用电客户约定的用电到期日期',
  `notify_mode` varchar(30) NULL COMMENT '用户每月电费的通知方式,引用国家电网公司营销管理代码类集:5110.57催费方式分类与代码:短信，通知单，电话，传真，E-MAIL等',
  `settle_mode` varchar(8) NULL COMMENT '用于区分是否分期结算
            01 分期结算，02 抄表结算',
  `status_code` varchar(8) NULL COMMENT '用电客户的状态说明，说明客户是否处于业扩变更中或已销户
            引用国家电网公司营销管理代码类集:5110.9 客户状态标志代码
            正常用电客户，当前新装客户，当前变更客户，已销户客户',
  `org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `rrio_code` varchar(8) NULL COMMENT '客户重要性等级：特级、一级、二级',
  `chk_cycle` int(11) NULL COMMENT '检查周期(单位：月)：用于存放客户检查周期信息，便于周期检查计划制定时，获取参数。',
  `last_chk_date` datetime NULL COMMENT '上次检查日期：用于存放客户上次检查日期，默认为客户的开户日期。',
  `checker_no` varchar(16) NULL COMMENT '人员编号：分管检查人员的人员编号。',
  `poweroff_code` varchar(8) NULL COMMENT '停电标志：01 已停电  02 未停电，反映客户当前是否处于停电状态',
  `transfer_code` varchar(8) NULL COMMENT '标识客户是否是转供相关客户，如果涉及转供，是属于转供户还是被转供户
            引用国家电网公司营销管理代码类集:5110.35 转供标志分类与代码
            无转供，转供户，被转供户',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段标识,用于表示用电客户所属的抄表段',
  `note_type_code` varchar(8) NULL COMMENT '用电客户每月电费默认打印的票据类型
            引用国家电网公司营销管理代码类集:5110.107票据类型
            普通发票，增值税发票，收据，无',
  `tmp_flag` varchar(8) NULL COMMENT '表示是否是临时用电的用电客户，且属于哪种临时用电
            01 装表临时用电，02 无表临时用电，03 非临时用电',
  `tmp_trade_code` varchar(8) NULL COMMENT '临时用电用户分类(为营商环境添加),01铁路、02公路、03桥梁、04公园、05绿道、06轨道交通、07农业水利排灌',
  `tmp_date` datetime NULL COMMENT '临时用电用户临时用电的到期日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `cons_market_type` varchar(8) NULL COMMENT '用户市场化类型：非市场化抄表段，市场化直接交易抄表段，市场化零售抄表段',
  `low_income` varchar(8) NULL COMMENT '低收入、五保用户',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `rural_cons_code` varchar(8) NULL COMMENT '用于区分是否为农网用电客户，对城乡类别进行分类编码，引用国家电网公司营销管理代码类集5110.104 处理现场分类与代码：01 城市   02 农村  03 特殊边远山区',
  `ps_volt` varchar(24) NULL COMMENT '原电压等级，已被VOLT_CODE代替，此字段暂时不删除',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。后付费用户选择03，费控用户选择01或是04，默认选01',
  `online_buy_flag` varchar(8) NULL COMMENT '购电标识： 0未申请  1处理中  2成功 3失败',
  `cons_tail_no` varchar(16) NULL COMMENT '用户尾号',
  `busi_scale` varchar(8) NULL COMMENT '企业规模：busiScale 01空，02大型企业、03中型企业、04小微企业、05其他',
  `market_prop_sort` varchar(8) NULL COMMENT '市场化用户分类：01	批发用户
02	零售用户
0301	普通代购用户
0302	正当退市转代购用户
0303	无正当理由退市转代购用户
0304	有燃煤自发电代购用户
0305	高耗能代购用户',
  `enterprise_property` varchar(8) NULL COMMENT '企业性质：01 国有经济组织、02 集体经济组织、03 民营经济组织、04 外资经济组织、05 混合所有制经济组织、06 非经济组织',
  `ac_charging_pile_num` int(11) NULL COMMENT '交流充电桩（台）',
  `dc_charging_pile_num` int(11) NULL COMMENT '直流充电桩（台）',
  `swap_station_num` int(11) NULL COMMENT '换电站（台）',
  `charging_gun_num` int(11) NULL COMMENT '充电枪（个）',
  `settle_flag` varchar(1) NULL COMMENT '结算标志，0 未结算   1 已结算，默认为null,市场化过户触发销户时写入0，供发起抄核时筛选用户使用',
  `combined_meter_flag` varchar(1) NULL COMMENT '合表用户标志  1 是  0 否',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_cons_cert_rela` (
  `id` bigint(20) NOT NULL COMMENT '用电客户证件关系实体记录的唯一标识，产生规则为流水号',
  `cert_id` bigint(20) NULL COMMENT '证件标识：实体记录的唯一标识',
  `cons_id` bigint(20) NULL COMMENT '用户的唯一标识，产生规则为流水号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_cons_contact_rela` (
  `id` bigint(20) NOT NULL COMMENT '用电客户联系信息关系实体唯一标识',
  `cons_id` bigint(20) NULL COMMENT '用户标识：记录的唯一标识',
  `contact_id` bigint(20) NULL COMMENT '联系信息标识：记录的唯一标识',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_cons_prc` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `sp_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NULL COMMENT '考虑到用户电价和用电客户关联的性能，冗余放置用户标识',
  `pf_std_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.27 功率因数考核标准代码,
            0	不考核
            1	考核标准0.8
            2	考核标准0.85
            3	考核标准0.9',
  `trade_code` varchar(8) NULL COMMENT '行业类别，目前使用国民经济行业分类与代码 （GB/T 4754－2002），例如：01 农业　 02 林业 　 03 畜牧业　 04 渔业',
  `prc_code` varchar(16) NULL COMMENT '通常根据用户的电压等级、用电类别，选择目录电价确定电价码，编码方式同目录电价的电价码编码方式。例如：10022001 大工业.10KV.电价',
  `ts_flag` varchar(8) NULL COMMENT '是否执行峰谷标志：是、否，当此标志为否时，即使用户安装分时表，执行的电价也是分时电价，计费时仍按照基准时段的单价计费',
  `fe_flag` varchar(8) NULL COMMENT '是否执行丰、平、枯水期标志，1：是，0：否',
  `fix_ratio` double(10,6) NULL COMMENT '固定力率:执行固定力率的用电客户的固定力率数值',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `rela_type` varchar(8) NULL COMMENT '电价关联类型:默认为空，关联普通用户；1为关联发电客户',
  `rnl_flag` varchar(8) NULL COMMENT '是否执行丰枯水期电价标识',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `reward_price` double(10,6) NULL COMMENT '奖励单价',
  `punish_price` double(10,6) NULL COMMENT '惩罚单价',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_cons_prc_tactic` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `sp_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NULL COMMENT '考虑到用户定价策略和用电客户关联的性能，冗余放置用户标识',
  `type_code` varchar(8) NULL COMMENT '描述用电客户受电点的定价策略：0 两部制，1 单一制',
  `ba_calc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.29 基本电费执行方式代码，包括：0 不计算、1 按容量、2 按需量、3 按容需对比、4容需并存',
  `dmd_spec_value` double(12,4) NULL COMMENT '需量核定值:按最大需量计算基本电费时，使用需量核定值属性，按容量计算基本电费或不计算基本电费时，不使用此属性',
  `pf_eval_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.28  功率因数考核方式代码，如
            0	不考核
            1	标准考核
            2	只奖不罚
            3	只罚不奖',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL,
  `dmd_status_code` varchar(8) NULL COMMENT '需量状态：01 运行、02  停用、03 拆除、04 暂停少量用电',
  `res_calc_mode` varchar(8) NULL COMMENT '系统备用费计算方式：01按用电变压器容量计算、02按发电机组容量计算、03按自发自用电量、04按发电量计算、05客户协议系统备用费固定额度、06不计算',
  `res_pro_fare` double(18,2) NULL COMMENT '协议额定值：与客户协议系统备用费额定值',
  `dmd_stop_date` date NULL COMMENT '需量停用日期',
  `dmd_plan_start_date` date NULL COMMENT '需量计划启用日期',
  `dmd_start_date` date NULL COMMENT '需量启用日期',
  `dmd_recover_value` double(12,4) NULL COMMENT '需量恢复值：记录需量暂停恢复时需要恢复的需量值',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_cont_info` (
  `id` bigint(20) NOT NULL COMMENT '低保、五保协议户标识',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `cont_acc` varchar(16) NULL COMMENT '低保帐号',
  `cont_name` varchar(256) NULL COMMENT '登记姓名',
  `cert_no` varchar(32) NULL COMMENT '身份证号',
  `cont_value` double(14,6) NULL COMMENT '优惠（协议）值',
  `share_mode` varchar(8) NULL COMMENT '分摊方式, 1 定量  ； 2定比。',
  `cont_amt` double(18,2) NULL COMMENT '优惠额度',
  `beg_ymd` varchar(8) NULL COMMENT '有效时间',
  `end_ymd` varchar(8) NULL COMMENT '失效时间',
  `cont_stat` varchar(2) NULL COMMENT '低保状态',
  `cons_id` bigint(20) NULL COMMENT '用户标识',
  `cons_no` varchar(16) NULL COMMENT '用户编号',
  `reg_name` varchar(16) NULL COMMENT '登记人员, 默认操作员',
  `reg_date` date NULL COMMENT '登记时间, 年月日时分秒',
  `reg_no` varchar(16) NULL COMMENT '协议编号',
  `cont_type` varchar(8) NULL COMMENT '类型（01低保或02五保、03协议）',
  `remark` varchar(256) NULL COMMENT '备注',
  `mp_id` bigint(20) NULL COMMENT '计量点标识',
  `tel_no` varchar(32) NULL COMMENT '联系电话',
  `effect_flag` int(11) NULL COMMENT '是否生效 1生效，0失效。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_contact` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `cust_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `contact_mode` varchar(8) NULL COMMENT '联系信息的分类，区分其不同的用途
            01 电气联系人、02 帐务联系人、03 停送电联系人
            根据各地管理要求可以扩充',
  `contact_source` varchar(8) NULL COMMENT '联系信息的产生来源，主要可以保证联系信息的正确使用和修改，如合同约定的联系信息95598业务不能修改。
            01 合同约定、02 95598、03 客户关系
            根据各地管理要求可以扩充',
  `contact_prio` int(11) NULL COMMENT '标识同一个联系类型下的联系信息的优先联系顺序，用数值小的标志优先级高的，如1和2比较，1代表优先级高，2代表优先级低',
  `contact_name` varchar(256) NULL COMMENT '联系人的姓名',
  `gender` varchar(8) NULL COMMENT '联系人的性别说明代码
            01 男，02 女',
  `dept_no` varchar(32) NULL COMMENT '联系人所在单位的部门描述信息',
  `title` varchar(32) NULL COMMENT '联系人的职务/职称描述信息',
  `office_tel` varchar(32) NULL COMMENT '联系人的办公电话，可存储多个',
  `backup_tel_fir` varchar(32) NULL COMMENT '备用电话1',
  `backup_tel_snd` varchar(32) NULL COMMENT '备用电话2',
  `homephone` varchar(32) NULL COMMENT '联系人的住宅电话，可存储多个',
  `mobile` varchar(32) NULL COMMENT '联系人的移动电话，可存储多个电话',
  `fax_no` varchar(32) NULL COMMENT '联系的传真号码，可存储多个',
  `addr` varchar(256) NULL COMMENT '联系的通讯地址',
  `postalcode` varchar(6) NULL COMMENT '联系地址的邮编',
  `email` varchar(32) NULL COMMENT '联系的电子邮箱，可存储多个',
  `family_addr` varchar(256) NULL COMMENT '联系人的家庭住址',
  `interest` varchar(256) NULL COMMENT '联系人的兴趣爱好',
  `work` varchar(256) NULL COMMENT '联系人的工作经历',
  `contact_remark` varchar(256) NULL COMMENT '联系的其他相关信息描述',
  `birthday` date NULL COMMENT '客户的出生日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `auth_no` varchar(32) NULL COMMENT '实人认证流水号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_cust` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cust_no` varchar(16) NULL COMMENT '客户外部标识，产生规则为流水号',
  `name` varchar(256) NULL COMMENT '客户的名称',
  `economy_type_code` varchar(8) NULL COMMENT '企业客户的经济类型
            来自于ＧＢ １２４０２  《经济类型代码》第一级
            01 全民所有制经济，02 集体所有制经济，03 私人所有制经济，04 混合所有制经济，05 其他所有制经济',
  `annual_gp` double(18,2) NULL COMMENT '年生产总值:企业客户的年生产总值',
  `credit_level_code` varchar(8) NULL COMMENT '通过信用评估评估出来的客户的信用等级
            引用国家电网公司营销管理代码类集:5110.135  客户评价等级分类与代码
            最高信用度等级，较高信用度等级，高信用度等级，中最高信用度等级，中较高信用度等级等',
  `value_level_code` varchar(8) NULL COMMENT '通过价值评估评出出来的客户的价值等级
            引用于国网标准代码集5110.135  客户评价等级分类与代码
            最高价值等级，较高价值等级，高价值等级，中最高价值等级，中较高价值等级等',
  `risk_level_code` varchar(8) NULL COMMENT '通过风险评估评估出的客户的风险等级
            引用国家电网公司营销管理代码类集:5110.135  客户评价等级分类与代码
            最高风险等级，较高风险等级，高风险等级，中最高风险等级，中较高风险等级等',
  `vip_flag` varchar(8) NULL COMMENT '通过VIP认定认定的客户是否属于VIP 客户的标志
            Y代表VIP客户,N 代表非VIP客户',
  `query_pwd` varchar(32) NULL COMMENT '客户用于电话或网站自助查询客户信息的密码',
  `enteprise_website` varchar(32) NULL COMMENT '企业客户的企业网址',
  `enteprise_scale` varchar(32) NULL COMMENT '企业客户的企业规模描述',
  `brief` varchar(256) NULL COMMENT '企业客户的简介',
  `reg_capital` double(18,2) NULL COMMENT '注册资本金:企业客户的注册资本金额',
  `t_captal` double(18,2) NULL COMMENT '资金总额:企业客户的资金总额',
  `legal_person` varchar(64) NULL COMMENT '企业客户的企业法人代表姓名',
  `oper_scope` varchar(256) NULL COMMENT '企业客户的企业的经营范围描述',
  `main_product` varchar(256) NULL COMMENT '企业客户的企业主要产品描述',
  `produce_tech` varchar(256) NULL COMMENT '企业客户的企业生产工艺描述',
  `output` varchar(256) NULL COMMENT '企业客户的企业产能描述',
  `vip_level` varchar(8) NULL COMMENT '通过VIP 认证认证的客户的VIP等级
            引用国家电网公司营销管理代码类集:5110.143 VIP客户等级代码
            钻石VIP客户，金卡VIP客户，银卡VIP客户，普通VIP客户，非VIP客户',
  `main_material` varchar(256) NULL COMMENT '企业客户的企业生产的主要原料描述',
  `supply_src` varchar(256) NULL COMMENT '企业客户的企业生产原材料的供应来源',
  `sales_amt` double(18,2) NULL COMMENT '销售额:企业客户的企业最近年度销售额',
  `sales_region` varchar(256) NULL COMMENT '企业客户的企业销售区域描述',
  `ps_ensure_prj` varchar(256) NULL COMMENT '电力企业针对本企业客户的重要保电项目描述',
  `power_cost_ratio` double(10,6) NULL COMMENT '电费占企业的成本比例:最近一次测算的电费占企业的成本比例描述',
  `industry_code` varchar(8) NULL COMMENT '客户的产业分类
            引用国家电网公司营销管理代码类集:5110.8 用电客户所属的产业分类与代码
            第一产业，第二产业，第三产业',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位编号',
  `query_pwd_type` varchar(16) NULL COMMENT '密码生成规则',
  `social_credit_code` varchar(32) NULL COMMENT '统一社会信用代码',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_elec_addr` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `province_code` varchar(8) NULL COMMENT '用户地址省码，说明用户地址属于哪个省，引用国家标准GB T 2260-2002',
  `city_code` varchar(8) NULL COMMENT '用户地址市码，说明用户地址属于哪个市(地区),,引用国家标准GB T 2260-2002',
  `county_code` varchar(8) NULL COMMENT '用户地址区县码，说明用户地址属于哪个市直辖区或市直属县，引用国家标准GB T 2260-2002',
  `street_code` varchar(256) NULL COMMENT '用户地址街道码（乡镇），根据各地情况编码',
  `village_code` varchar(256) NULL COMMENT '用户地址居委会（村），根据各地情况编码',
  `road_code` varchar(256) NULL COMMENT '用户地址所在道路码，根据各地情况编码',
  `community_code` varchar(256) NULL COMMENT '用户地址小区码，根据各地情况编码',
  `plate_no` varchar(256) NULL COMMENT '用户地址的门牌号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_elec_data` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NULL COMMENT '用电用户唯一标识',
  `file_name` varchar(128) NULL COMMENT '文件名称',
  `doc_no` varchar(32) NULL COMMENT '资料外部唯一标识',
  `type_code` varchar(32) NULL COMMENT '资料的分类
            01 申请报告，02 产权证明 等',
  `doc_name` varchar(256) NULL COMMENT '资料的名称说明',
  `copies` int(11) NULL COMMENT '资料的份数',
  `act_code` varchar(16) NULL COMMENT '用于表示材料接收的业务环节代码n            如 高压新增的受理，高压增容的归档 等环节的代码',
  `recipient_name` varchar(64) NULL COMMENT '资料接收人的姓名',
  `rcv_time` datetime NULL COMMENT '资料接收的时间',
  `rpt_date` datetime NULL COMMENT '资料报送的时间',
  `submit_name` varchar(64) NULL COMMENT '资料报送人的姓名',
  `checker_name` varchar(64) NULL COMMENT '资料的审查人姓名',
  `chk_date` datetime NULL COMMENT '资料的审查时间',
  `pass_code` varchar(8) NULL COMMENT '资料审查后是否合格
            01 是，02 否',
  `opinion_explain` varchar(256) NULL COMMENT '审查的意见的说明',
  `data_remark` varchar(256) NULL,
  `loc` varchar(256) NULL COMMENT '资料的物理存放位置',
  `directory` varchar(32) NULL COMMENT '资料的电子扫描文件的存放路径',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `ds_org_no` varchar(32) NULL COMMENT '设计单位编号',
  `drawing_source` varchar(256) NULL COMMENT '图纸来源单位',
  `if_standard` varchar(8) NULL COMMENT '是否使用标准套图',
  `design_unit` varchar(20) NULL COMMENT '设计单位',
  `use_code` int(11) NULL COMMENT '是否使用标准套图',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_acc_info` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `gc_id` bigint(20) NULL COMMENT '关联发电客户实体的标识',
  `pay_method` varchar(8) NULL COMMENT '电费的支付方式：
            01 转账
            02 代发',
  `bank_code` varchar(8) NULL COMMENT '开户银行的编码',
  `bank_acct` varchar(32) NULL COMMENT '开户账号信息',
  `bank_name` varchar(256) NULL COMMENT '开户银行的名称',
  `acct_name` varchar(256) NULL COMMENT '账户名称',
  `bill_type` varchar(8) NULL COMMENT '票据类型： 01 增值税发票 02 普通发票 03 其他',
  `pay_protocol` varchar(32) NULL COMMENT '支付协议号',
  `tax_rate` double(8,2) NULL COMMENT '税率',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_cons_cert_rela` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `gc_id` bigint(20) NULL COMMENT '发电客户标',
  `cert_id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`, `cert_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_cons_gc_rela` (
  `id` bigint(20) NOT NULL COMMENT '本实体唯一标识',
  `gc_id` bigint(20) NULL COMMENT '关联发电客户实体的标识',
  `rela_cons_id` bigint(20) NULL COMMENT '发电客户关联的用电客户的标识',
  `inure_flag` varchar(8) NULL COMMENT '01 是，02  否',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_cp` (
  `id` bigint(20) NOT NULL COMMENT '主键标识',
  `gn_id` bigint(20) NULL COMMENT '公共连接点标识',
  `cp_name` varchar(256) NULL COMMENT '接入点名称',
  `cp_cap` double(16,6) NULL COMMENT '接入点容量',
  `cp_volt` varchar(8) NULL COMMENT '接入点电压',
  `ps_switch_mode` varchar(8) NULL COMMENT '接入点之间的切换方式：
            01 手动
            02 自动',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_gc` (
  `id` bigint(20) NOT NULL COMMENT '关联发电客户实体的标识',
  `gc_no` varchar(16) NULL COMMENT '发电客户的外部标识
            引用国家电网公司营销管理代码类集',
  `cust_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `gc_name` varchar(256) NULL COMMENT '发电客户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过发电客户名称直接识别。',
  `orgn_gc_no` varchar(16) NULL COMMENT '原发电客户编号，用于系统升级的时候发电客户编号重新编号可以在一段时间内继续使用原发电客户编号查询发电客户信息',
  `gc_sort_code` varchar(8) NULL COMMENT '发电客户一种常用的分类方式，方便发电客户的管理
            引用国家电网公司营销管理代码类集
            01 高压，02 低压',
  `gc_addr` varchar(256) NOT NULL COMMENT '发电客户的发电地址（项目地址）',
  `trade_code` varchar(8) NULL COMMENT '发电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `contract_cap` double(16,6) NULL COMMENT '合同约定的本发电用户的装机容量',
  `volt_code` varchar(8) NULL COMMENT '发电客户的并网电压等级代码，多个并网点时取并网点电压等级最高的并网电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `build_date` datetime NULL COMMENT '电子发电客户档案的首次建立日期',
  `status_code` varchar(8) NULL COMMENT '发电客户的状态说明，说明客户是否处于发电业务中或已销户
            引用国家电网公司营销管理代码类集
            0 正常发电客户 1 当前新装客户 2 当前变更客户 9 已销户客户',
  `gc_date` datetime NULL COMMENT '发电客户的首次并网日期',
  `cancel_date` datetime NULL COMMENT '销户业务信息归档的日期',
  `org_no` varchar(32) NULL COMMENT '管理单位编码，一般是指的发电用户的直接管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `chk_cycle` int(11) NULL COMMENT '检查周期(单位：月)：用于存放客户检查周期信息，便于周期检查计划制定时，获取参数。',
  `last_chk_date` datetime NULL COMMENT '上次检查日期：用于存放客户上次检查日期，默认为客户的开户日期。',
  `checker_no` varchar(32) NULL COMMENT '人员编号：分管检查人员的人员编号。',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段标识,用于表示发电客户所属的抄表段',
  `abso_mode` varchar(8) NULL COMMENT '发电客户发电量的消纳方式
            引用国家电网公司营销管理代码类集
            01 全部自用 02 全部上网  03自发自用余电上网',
  `gc_type` varchar(8) NULL COMMENT '客户类别：
            01 同一法人
            02 不同法人
            03 居民客户',
  `invest_mode` varchar(8) NULL COMMENT '分布式电源的投资模式：
            01 自投资
            02 合同能源类型
            03 其他',
  `cen_gov_sub` varchar(8) NULL COMMENT '中央财政补助模式：
            01 金太阳
            02 金屋顶
            03 度电补助
            04 光电建筑一体化',
  `pro_gra` varchar(8) NULL COMMENT '省级是否补助：
            01 是
            02 否',
  `city_gra` varchar(8) NULL COMMENT '市级是否补助：
            01 是
            02 否',
  `county_gra` varchar(8) NULL COMMENT '县级是否补助：
            01 是
            02 否',
  `taxer_tpye` varchar(8) NULL COMMENT '纳税人类型：
            01 一般纳税人
            02 非一般纳税人',
  `switch_type` varchar(8) NULL COMMENT '接入方式
            01 用户侧 02公共电网',
  `inst_loc` varchar(256) NULL COMMENT '安装的物理位置',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `elec_gener_type` varchar(8) NULL COMMENT '发电方式',
  `owner_classify` varchar(8) NULL COMMENT '业主分类',
  `owner_property` varchar(8) NULL COMMENT '业主性质',
  `resource_area` varchar(8) NULL COMMENT '01 Ⅰ类资源区        02 Ⅱ类资源区        03Ⅲ类资源区',
  `value_added_tax` varchar(32) NULL COMMENT '百分数',
  `elec_type_code` varchar(8) NULL COMMENT '发电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `run_cap` double(16,6) NULL COMMENT '运行容量:发电用户正在使用的合同容量，如暂停客户，在暂停期间其运行容量等于合同容量减去已暂停的容量',
  `fc_cust_type` varchar(2) NULL COMMENT '发电客户分类:
2 分布式能源；
3电厂发电
默认为2',
  `calc_order` int(11) NULL COMMENT '计算顺序',
  `manage_agency` varchar(8) NULL COMMENT '管理机构',
  `install_cap` double(16,6) NULL COMMENT '装机容量',
  `owner_ship` varchar(8) NULL COMMENT '产权归属',
  `part_basin` varchar(32) NULL COMMENT '所属流域',
  `manage_org` varchar(8) NULL COMMENT '管理机构：01 自有电厂、02 并网新能源',
  `settle_flag` varchar(1) NULL COMMENT '结清标志 0 未结清 1已结清',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_gc_addr` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `gc_id` bigint(20) NULL COMMENT '关联发电客户实体的标识',
  `province_code` varchar(8) NULL COMMENT '发电客户地址省码，说明用户地址属于哪个省，引用国家标准GB T 2260-2002',
  `city_code` varchar(8) NULL COMMENT '发电客户地址市码，说明用户地址属于哪个市(地区),,引用国家标准GB T 2260-2002',
  `county_code` varchar(8) NULL COMMENT '发电客户地址区县码，说明用户地址属于哪个市直辖区或市直属县，引用国家标准GB T 2260-2002',
  `street_code` varchar(256) NULL COMMENT '用户地址街道码（乡镇），根据各地情况编码',
  `village_code` varchar(256) NULL COMMENT '用户地址居委会（村），根据各地情况编码',
  `road_code` varchar(256) NULL COMMENT '用户地址所在道路码，根据各地情况编码',
  `community_code` varchar(256) NULL COMMENT '用户地址小区码，根据各地情况编码',
  `plate_no` varchar(256) NULL COMMENT '发电客户地址的门牌号',
  `pos_x` varchar(32) NULL COMMENT '经度',
  `pos_y` varchar(32) NULL COMMENT '维度',
  `pos_z` varchar(16) NULL COMMENT '高程',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_gc_arc` (
  `id` bigint(20) NOT NULL COMMENT '关联发电客户实体的标识',
  `app_no` varchar(32) NOT NULL COMMENT '工单编号',
  `gc_no` varchar(16) NULL COMMENT '发电客户的外部标识
            引用国家电网公司营销管理代码类集',
  `cust_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `gc_name` varchar(256) NULL COMMENT '发电客户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过发电客户名称直接识别。',
  `orgn_gc_no` varchar(16) NULL COMMENT '原发电客户编号，用于系统升级的时候发电客户编号重新编号可以在一段时间内继续使用原发电客户编号查询发电客户信息',
  `gc_sort_code` varchar(8) NULL COMMENT '发电客户一种常用的分类方式，方便发电客户的管理
            引用国家电网公司营销管理代码类集
            01 高压，02 低压',
  `gc_addr` varchar(256) NOT NULL COMMENT '发电客户的发电地址（项目地址）',
  `trade_code` varchar(8) NULL COMMENT '发电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `contract_cap` double(16,6) NULL COMMENT '合同约定的本发电用户的装机容量',
  `volt_code` varchar(8) NULL COMMENT '发电客户的并网电压等级代码，多个并网点时取并网点电压等级最高的并网电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `build_date` datetime NULL COMMENT '电子发电客户档案的首次建立日期',
  `status_code` varchar(8) NULL COMMENT '发电客户的状态说明，说明客户是否处于发电业务中或已销户
            引用国家电网公司营销管理代码类集
            0 正常发电客户 1 当前新装客户 2 当前变更客户 9 已销户客户',
  `gc_date` datetime NULL COMMENT '发电客户的首次并网日期',
  `cancel_date` datetime NULL COMMENT '销户业务信息归档的日期',
  `org_no` varchar(32) NULL COMMENT '管理单位编码，一般是指的发电用户的直接管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `chk_cycle` int(11) NULL COMMENT '检查周期(单位：月)：用于存放客户检查周期信息，便于周期检查计划制定时，获取参数。',
  `last_chk_date` datetime NULL COMMENT '上次检查日期：用于存放客户上次检查日期，默认为客户的开户日期。',
  `checker_no` varchar(32) NULL COMMENT '人员编号：分管检查人员的人员编号。',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段标识,用于表示发电客户所属的抄表段',
  `abso_mode` varchar(8) NULL COMMENT '发电客户发电量的消纳方式
            引用国家电网公司营销管理代码类集
            01 全部自用 02 全部上网  03自发自用余电上网',
  `gc_type` varchar(8) NULL COMMENT '客户类别：
            01 同一法人
            02 不同法人
            03 居民客户',
  `invest_mode` varchar(8) NULL COMMENT '分布式电源的投资模式：
            01 自投资
            02 合同能源类型
            03 其他',
  `cen_gov_sub` varchar(8) NULL COMMENT '中央财政补助模式：
            01 金太阳
            02 金屋顶
            03 度电补助
            04 光电建筑一体化',
  `pro_gra` varchar(8) NULL COMMENT '省级是否补助：
            01 是
            02 否',
  `city_gra` varchar(8) NULL COMMENT '市级是否补助：
            01 是
            02 否',
  `county_gra` varchar(8) NULL COMMENT '县级是否补助：
            01 是
            02 否',
  `taxer_tpye` varchar(8) NULL COMMENT '纳税人类型：
            01 一般纳税人
            02 非一般纳税人',
  `switch_type` varchar(8) NULL COMMENT '接入方式
            01 用户侧 02公共电网',
  `inst_loc` varchar(256) NULL COMMENT '安装的物理位置',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `elec_gener_type` varchar(8) NULL COMMENT '发电方式',
  `owner_classify` varchar(8) NULL COMMENT '业主分类',
  `owner_property` varchar(8) NULL COMMENT '业主性质',
  `resource_area` varchar(8) NULL COMMENT '01 Ⅰ类资源区        02 Ⅱ类资源区        03Ⅲ类资源区',
  `value_added_tax` varchar(32) NULL COMMENT '百分数',
  `elec_type_code` varchar(8) NULL COMMENT '发电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `run_cap` double(16,6) NULL COMMENT '运行容量:发电用户正在使用的合同容量，如暂停客户，在暂停期间其运行容量等于合同容量减去已暂停的容量',
  `calc_order` int(11) NULL COMMENT '计算顺序',
  `manage_agency` varchar(8) NULL COMMENT '管理机构',
  `install_cap` double(16,6) NULL COMMENT '装机容量',
  `owner_ship` varchar(8) NULL COMMENT '产权归属',
  `part_basin` varchar(32) NULL COMMENT '所属流域',
  `manage_org` varchar(8) NULL COMMENT '管理机构：01 自有电厂、02 并网新能源',
  `settle_flag` varchar(1) NULL COMMENT '结清标志 0 未结清 1已结清',
  PRIMARY KEY (`id`, `app_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_gc_contact_rela` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `gc_id` bigint(20) NULL COMMENT '发电客户标',
  `contact_id` bigint(20) NOT NULL COMMENT '联系信息标识',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`, `contact_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_geg` (
  `id` bigint(20) NOT NULL,
  `geg_no` varchar(32) NULL COMMENT '集团编号',
  `geg_name` varchar(100) NULL COMMENT '集团名称',
  `org_no` varchar(32) NULL COMMENT '管理单位',
  `state_code` varchar(8) NULL COMMENT '状态',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_user` varchar(32) NULL COMMENT '修改人',
  `create_time` datetime NULL COMMENT '创建时间',
  `update_time` datetime NULL COMMENT '修改时间',
  `remark` varchar(256) NULL COMMENT '备注',
  `stats_flag` varchar(8) NULL COMMENT '参与统计标志 1 是  0 否',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_geg_gc_rela` (
  `id` bigint(20) NOT NULL,
  `geg_id` bigint(20) NULL COMMENT '集团标识',
  `gc_id` bigint(20) NULL COMMENT '发电厂标识',
  `gw_prc` double(12,8) NULL COMMENT '过网单价',
  `as_share_flag` varchar(8) NULL COMMENT '是否参与售外网分摊',
  `as_share_order` int(8) NULL COMMENT '售外网分摊批次',
  `rfspuh_share_flag` varchar(8) NULL COMMENT '是否参与拒购分摊',
  `rfspuh_share_order` int(8) NULL COMMENT '拒购分摊批次',
  `ddtgw_pq_flag` varchar(8) NULL COMMENT '是否抵扣过网',
  `ddtgw_pq_order` int(8) NULL COMMENT '抵扣过网顺序',
  `create_user` varchar(32) NULL,
  `update_user` varchar(32) NULL,
  `create_time` timestamp NULL,
  `update_time` timestamp NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_gn` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `gn_no` varchar(16) NULL COMMENT '公共连接点编号',
  `gc_id` bigint(20) NULL COMMENT '关联发电客户实体的标识',
  `phase_code` varchar(8) NULL COMMENT '接入的相数分类
            引用国家电网公司营销管理代码类集:5110.12电源相数分类与代码
            单相电源，三相电源',
  `subs_id` bigint(20) NULL COMMENT '接入路径上的变电站的标识,',
  `line_id` bigint(20) NULL COMMENT '接入路径上的线路的标识，',
  `tg_id` bigint(20) NULL COMMENT '接入路径上台区的标识，',
  `gn_volt` varchar(8) NULL COMMENT '公共连接点的电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `gn_cap` double(16,6) NULL COMMENT '公共连接点的接入电网容量',
  `linein_mode` varchar(8) NULL COMMENT '线路的进线方式
            引用国家电网公司营销管理代码类集:5110.18线路敷设方式分类与代码
            架空，电缆直埋，电缆架空，电缆桥架，电缆隧道',
  `linein_pole_no` varchar(32) NULL COMMENT '进线杆的编号',
  `lv_box_no` varchar(32) NULL COMMENT '低压接线箱号',
  `pr_point` varchar(256) NULL COMMENT '接入路径上的产权分界点的说明
            01 接户线用户端最后支持物、02 用户厂界外第一断路器或第一支持物、03 用户配电室前的第一断路器或第一支持物、用户厂界外第一基电杆、04 用户变电站外第一基电杆、05 公用线路分支杆、06 专用线路接引的公用变电站外第一基电杆、07 电能表出线20cm、08 最后一个支持物',
  `protect_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.14电源保护方式分类与代码
            电源的保护方式分类
            10KV及以上高压客户开关保护(客户侧、电源侧)，10KV及以上高压客户自落熔丝保护(电源测))，低压客户开关保护(客户侧) ，低压客户熔丝保护(电源侧，其它',
  `relay_protect_mode` varchar(8) NULL COMMENT '公共连接点的继电保护类型
            01 瓦斯保护纵,02 差动保护,03 电流和电压保护,04 零序保护,05 过负荷保护',
  `remark` varchar(256) NULL COMMENT '公共连接点的其他情况说明',
  `type_code` varchar(8) NULL COMMENT '公共连接点的类型
            01 公变、02 专变、03 专线、04 共用专变',
  `gn_attr` varchar(8) NULL COMMENT '公共连接点的性质分类，
            01 主供电源，02 备用电源，03 常用互为备用',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_gn_mp_rela` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `m_c_id` bigint(20) NULL COMMENT '容器所属的计量点唯一标识号',
  `mp_id` bigint(20) NULL COMMENT '计量点标识',
  `gn_id` bigint(20) NULL COMMENT '公共连接点标识',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_gp` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `pro_app_doc` varchar(256) NULL COMMENT '按照业务规则生成',
  `cp_id` bigint(20) NULL COMMENT '接入点标识',
  `gp_name` varchar(256) NULL COMMENT '并网点的名称',
  `gp_remark` varchar(256) NULL COMMENT '并网点其他信息描述',
  `switch_volt` varchar(8) NULL COMMENT '并网点的电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `ps_switch_mode` varchar(8) NULL COMMENT '接入点之间的切换方式
            01 手动、02 自动',
  `gp_cap` double(16,6) NULL COMMENT '并网点容量',
  `gc_id` bigint(20) NULL COMMENT '发电客户标识',
  `gc_type_code` varchar(8) NULL COMMENT '发电方式',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_gp_mp_rela` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `m_c_id` bigint(20) NULL COMMENT '容器所属的计量点唯一标识号',
  `mp_id` bigint(20) NULL COMMENT '计量点标识',
  `gp_id` bigint(20) NULL COMMENT '并网点标识',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_mechanism` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `gc_id` bigint(20) NOT NULL COMMENT '发电用户id',
  `gc_sort` varchar(8) NULL COMMENT '发电类别 01 集中式  02 分布式 03 分散式',
  `pro_sort` varchar(8) NULL COMMENT '项目投运类别 01 存量  02 增量',
  `mechanism_pq_max` bigint(20) NULL COMMENT '机制电量上限规模',
  `mechanism_pq` bigint(20) NULL COMMENT '机制电量',
  `mechanism_prc` double(20,8) NULL COMMENT '机制电价',
  `execute_year` varchar(8) NULL COMMENT '执行年限',
  `start_time_type` varchar(8) NULL COMMENT '执行开始时间类别  01 申报投产时间  02 竞价入选时间  03 实际投产时间',
  `start_time` datetime NULL COMMENT '执行开始时间',
  `end_time_type` varchar(8) NULL COMMENT '执行终止时间类别  01 自愿退出  02 到期退出',
  `end_time` datetime NULL COMMENT '执行终止时间',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `pq_ratio` double NULL COMMENT '机制电量比例',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_mechanism_det` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `mechanism_id` bigint(20) NOT NULL COMMENT '机制信息id',
  `mechanism_pq` bigint(20) NULL COMMENT '机制电量',
  `amt_ym` varchar(6) NULL COMMENT '电费年月',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_pro_type` (
  `id` bigint(20) NOT NULL COMMENT '本实体属性的唯一标识，产生规则为流水号',
  `proinfo_id` bigint(20) NULL COMMENT '项目信息标识',
  `pro_type` varchar(8) NULL COMMENT '项目类型包括：
            01 光伏发电
            02 天然气三联供
            03 生物质发电
            04 风电
            05 地热发电
            06 海洋能发电
            07 资源综合利用发电（含煤矿瓦斯发电）',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_proinfo` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `pro_app_doc` varchar(256) NOT NULL COMMENT '按照业务规则生成',
  `prj_name` varchar(256) NULL COMMENT '发电项目的项目名称',
  `pro_addr` varchar(256) NULL COMMENT '发电项目的项目地址',
  `investor` varchar(256) NULL COMMENT '发电项目的投资方',
  `pro_contact` varchar(256) NULL COMMENT '发电项目的联系人',
  `contact_tel` varchar(32) NULL COMMENT '发电项目的联系人电话',
  `final_cap` double(16,6) NULL COMMENT '发电项目的终期规模',
  `installed_cap` double(16,6) NULL COMMENT '发电项目的投产规模或装机容量',
  `finish_date` date NULL COMMENT '计划投产日期',
  `approve_level` varchar(8) NULL COMMENT '并网申请项目的核准级别要求：
            01 省级核准
            02 地市级核准
            03 省级备案
            04 地市级备案
            05 其他',
  `pro_des` varchar(256) NULL COMMENT '发电项目的项目描述',
  `records_date` date NULL COMMENT '备案时间',
  `pro_app_time` date NULL COMMENT '项目批复时间',
  `confirm_no` varchar(120) NULL COMMENT '项目确认后的文号',
  `confirm_time` date NULL COMMENT '项目确认时间',
  `design_gra_pq` double(12,4) NULL COMMENT '项目设计年发电量，单位为万千瓦时',
  `expect_gra_pq` double(12,4) NULL COMMENT '项目预计年发电量，单位为万千瓦时',
  `disc_power_brownouts` varchar(256) NULL COMMENT '项目弃光限电情况',
  `load_type` varchar(8) NULL COMMENT '项目的负荷类型，数据与用户行业分类相同',
  `operat_mode` varchar(8) NULL COMMENT '项目的运营模式，同投资模式，01 自投资，02 合同能源类型',
  `prc_rent` decimal(10,6) NULL COMMENT '回报方式',
  `pro_amo_mon` decimal(18,2) NULL COMMENT '项目金额',
  `begin_build_date` date NULL COMMENT '项目开工建设时间',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `pro_type` varchar(8) NULL COMMENT '项目类型',
  `build_way` varchar(8) NULL COMMENT '建设方式',
  `dispatch_rela` varchar(8) NULL COMMENT '调度关系',
  `pro_no` varchar(120) NULL COMMENT '项目编号',
  `pro_filing_cap` double(16,6) NULL COMMENT '项目备案容量,千瓦kw',
  `distributed_flag` varchar(8) NULL COMMENT '是否为分布式;0否，1是',
  `poverty_project` varchar(8) NULL COMMENT '是否扶贫项目;0否，1是',
  `generat_cap` double(16,6) NULL COMMENT '发电容量千瓦kw',
  `pro_fili_no` varchar(120) NULL COMMENT '项目备案文号',
  `org_no` varchar(32) NULL COMMENT '管理单位',
  `pro_sub_type` varchar(8) NULL COMMENT '发电子类型',
  `connect_type` varchar(8) NULL COMMENT '项目接网类型',
  `pro_status` varchar(8) NULL COMMENT '项目状态',
  `pro_sort` varchar(8) NULL COMMENT '项目类别：01 户用  02 工商业',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_fc_proinfo_gc_rela` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `proinfo_id` bigint(20) NULL COMMENT '项目信息标识',
  `gc_id` bigint(20) NULL COMMENT '发电客户实体的标识',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_it_run` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识号，取自营销设备域的互感器信息实体',
  `inst_loc` varchar(256) NULL COMMENT '互感器安装的物理位置',
  `inst_date` datetime NULL COMMENT '互感器的安装日期',
  `sort_code` varchar(8) NULL COMMENT '01电压互感器、02电流互感器、03组合式互感器......',
  `phase_code` varchar(8) NULL COMMENT '互感器连接相别，引用代码“互感器连接相别”，包括：
                        01，A相
                        02，B相
                        03，C相
                        04，AB相
                        05，AC相
                        06，BC相
                        07，AB相+ BC相',
  `current_ratio_code` varchar(8) NULL COMMENT '当前使用的电流变比值，引用国家电网公司营销管理代码类集:5110.76电流互感器变比分类与代码（00 10/5、01 20/5、02 25/5、03 30/5、04 40/5、05 50/5、06 60/5、07 75/5、08 80/5、09 100/5、10 120/5、11 150/5、12 200/5、13 250/5、14 300/5、15 400/5、16 500/5、17 600/5、18 750/5、19 800/5、20 1000/5、21 1200/5、22 1500/5、23 2000/5、24 15/5、25 5/5、26 37.5/5、27 2500/5、28 3000/5、29 5000/5、30 10000/5、31 1250/5、32 315/5、33 160/5、34 35/5......）',
  `volt_ratio_code` varchar(8) NULL COMMENT '当前使用的电压变比值，引用国家电网公司营销管理代码类集:5110.77电压互感器变比分类与代码（00 27500/100、01 6000/100、02 10000/100、03 35000/100、04 110000/100、05 220000/100、06 66000/100、07 60000/100、08 3300/110、09 3000/100、10 100000/100、11 10000/10、12 1000/100......）',
  `priv_flag` varchar(8) NULL COMMENT '标明是否是计量专用互感器，包括01是、02否',
  `org_no` varchar(32) NULL COMMENT '供电管理单位的代码',
  `winding_no` varchar(32) NULL COMMENT '标明互感器的计量绕组编号',
  `inst_mode` varchar(8) NULL COMMENT '互感器安装方式，包括01母排固定、02底板固定等',
  `last_chk_date` datetime NULL COMMENT '上次现场检验日期',
  `rotate_cycle` mediumint(5) NULL COMMENT '轮换周期',
  `rotate_valid_date` datetime NULL COMMENT '默认不填，只有抽检确认后需要延长时更新填写',
  `chk_cycle` int(11) NULL COMMENT '现场检验周期',
  `frst_wiring_mode` varchar(24) NULL COMMENT '一次接线方式：P1-P2.P1-P3',
  `frst_link_mode` varchar(24) NULL COMMENT '一次连接方式：串联.并联',
  `type_code` varchar(8) NULL COMMENT '互感器类型',
  `model_code` varchar(8) NULL COMMENT '型号:互感器的型号。',
  `rv_code` varchar(8) NULL COMMENT '互感器电压',
  `ta_pre_code` varchar(8) NULL COMMENT 'TA准确度等级: 引用国家电网公司营销管理代码类集:5110.81互感器准确度等级分类与代码',
  `tv_pre_code` varchar(8) NULL COMMENT 'TV准确度等级: 引用国家电网公司营销管理代码类集:5110.81互感器准确度等级分类与代码',
  `manufacturer` varchar(16) NULL COMMENT '制造单位:生产厂家',
  `belong_dept` varchar(32) NULL COMMENT '所在单位:互感器当前所在单位',
  `chk_date` date NULL COMMENT '最近检定日期',
  `cons_id` bigint(20) NULL COMMENT '用户标识:本实体记录的唯一标识，产生规则为流水号',
  `mp_id` bigint(20) NULL COMMENT '计量点标识:容器所属的计量点唯一标识号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  `bar_code` varchar(32) NULL COMMENT '条形码:引用国家电网公司营销管理代码类集:5110.66互感器编号规则',
  `asset_no` varchar(32) NULL COMMENT '资产编号:资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '出厂编号:厂家印制的编号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_market_actual_variety` (
  `id` varchar(36) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `user_id` varchar(40) NULL COMMENT '用户市场主体 ID',
  `cons_no` varchar(32) NULL COMMENT '用户编号',
  `cons_name` varchar(32) NULL COMMENT '用户名称',
  `seller_id` varchar(255) NULL COMMENT '售电公司 ID,如果是批发用户传输 null',
  `seller_name` varchar(255) NULL COMMENT '售电公司名称,如果是批发用户传输 null',
  `tr_type_name` varchar(255) NULL COMMENT '实际交易品种,按每年实际品种传输中文品种名称',
  `year` int(11) NULL COMMENT '交易年份',
  `month` int(11) NULL COMMENT '交易月份',
  `type` varchar(8) NULL COMMENT '状态： 0 新增 1 变更 2 删除',
  `timestamp` datetime NULL COMMENT '当前时间',
  `appKey` varchar(255) NULL COMMENT '市场主体接入交易平台后，为每个应用分配的appKey',
  `sign` text NULL COMMENT '以上参数的签名',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `cons_status` int(11) NULL COMMENT '户号状态 0失效1有效',
  `remarks` varchar(255) NULL COMMENT '备注',
  `ymd` char(8) NULL COMMENT '年月日',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_market_actual_variety_init` (
  `id` varchar(36) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `user_id` varchar(255) NULL COMMENT '用户市场主体 ID',
  `cons_no` varchar(32) NULL COMMENT '用户编号',
  `cons_name` varchar(32) NULL COMMENT '用户名称',
  `seller_id` varchar(255) NULL COMMENT '售电公司 ID,如果是批发用户传输 null',
  `seller_name` varchar(255) NULL COMMENT '售电公司名称,如果是批发用户传输 null',
  `tr_type_name` varchar(255) NULL COMMENT '实际交易品种,按每年实际品种传输中文品种名称',
  `year` int(11) NULL COMMENT '交易年份',
  `month` int(11) NULL COMMENT '交易月份',
  `type` varchar(8) NULL COMMENT '状态： 0 新增 1 变更 2 删除',
  `timestamp` datetime NULL COMMENT '当前时间',
  `appKey` varchar(255) NULL COMMENT '市场主体接入交易平台后，为每个应用分配的appKey',
  `sign` text NULL COMMENT '以上参数的签名',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `cons_status` int(11) NULL COMMENT '户号状态 0失效1有效',
  `remarks` varchar(255) NULL COMMENT '备注',
  `ymd` char(8) NULL COMMENT '年月日',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_market_userinfo` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `market_type` varchar(8) NULL COMMENT '01市场化直接交易用户02市场化零售交易用户',
  `belong_deal_center` varchar(8) NULL COMMENT '所属交易中心01山西交易中心02北京交易中心',
  `deal_center_no` varchar(16) NULL COMMENT '交易中心编号',
  `effect_date` date NULL COMMENT '用户信息生效日期',
  `expiry_date` date NULL COMMENT '用户信息失效日期',
  `deal_mode` varchar(8) NULL COMMENT '01输配模式02价差模式',
  `rela_prc_code` varchar(12) NULL,
  `market_user_no` varchar(40) NULL COMMENT '市场化客户编号',
  `region` varchar(8) NULL COMMENT '所属地区',
  `market_user_name` varchar(256) NULL COMMENT '市场化客户名称',
  `volt_code` varchar(8) NULL COMMENT '用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码          引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `cust_addr` varchar(256) NULL COMMENT '市场化客户地址',
  `remark` varchar(256) NULL COMMENT '备注',
  `effect_ym` varchar(6) NULL COMMENT '用户申请生效年月',
  `expiry_ym` varchar(6) NULL COMMENT '用户申请失效年月',
  `account_set` varchar(6) NULL COMMENT '交易账户设置',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `status` varchar(4) NULL COMMENT '市场化用户状态，已签订合同才可真正参与交易(1：申请，2：已注册，0：已签订交易合同，9：注销，默认1)',
  `type_code` varchar(5) NULL COMMENT '注册类型 1.主体注册，2 自然',
  `social_credit_code` varchar(32) NULL COMMENT '证件号码：统一社会信用代码（type_code为 1）/自然人身份证（type_code为 2）',
  `xh_flag` varchar(8) NULL COMMENT '现货交易标志',
  `telephone` varchar(100) NULL COMMENT '联系电话',
  `linkman` varchar(100) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_meter` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识号，取自营销设备域的电能表信息实体。',
  `inst_loc` varchar(256) NULL COMMENT '电能表安装的物理位置',
  `inst_date` date NULL COMMENT '安装日期',
  `t_factor` double(10,2) NULL COMMENT '综合倍率:电能表综合倍率=电能表自身倍率*同一计量点下电流互感器的倍率*同一计量点下电压互感器的倍率',
  `ref_meter_flag` varchar(8) NULL COMMENT '标明电能表是否是参考表，包括01是、02否',
  `ref_meter_id` bigint(20) NULL COMMENT '标明当前电能表用于结算用途时，参考那块电能表计量结算。',
  `validate_code` varchar(32) NULL COMMENT '用于集抄时的验证码',
  `module_no` varchar(32) NULL COMMENT '定义电能表是集抄时，对应的模块编号',
  `org_no` varchar(32) NULL COMMENT '供电管理单位的代码',
  `mr_factor` varchar(8) NULL COMMENT '定义电能表的抄表难度系数值，根据量测域中事先定义的抄表难度标准系数和具体数据计算而来。',
  `last_chk_date` date NULL COMMENT '上次现场检验日期',
  `rotate_cycle` int(11) NULL COMMENT '轮换周期',
  `rotate_valid_date` date NULL COMMENT '默认不填，只有抽检确认后需要延长时更新填写',
  `chk_cycle` int(11) NULL COMMENT '现场检验周期',
  `comm_addr1` varchar(32) NULL COMMENT '通讯地址1',
  `comm_addr2` varchar(16) NULL COMMENT '通讯地址2',
  `comm_no` varchar(8) NULL COMMENT '通讯规约：645……',
  `baudrate` varchar(16) NULL COMMENT '电能表的波特率',
  `comm_mode` varchar(8) NULL COMMENT '通讯方式：485、gprs、红外……',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `cons_id` bigint(20) NULL COMMENT '用电客户ID',
  `mp_id` bigint(20) NULL COMMENT '计量点ID',
  `asset_no` varchar(32) NULL COMMENT '计量点投运日期资产编号:资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '出厂编号:厂家印制的编号',
  `meas_box` varchar(32) NULL COMMENT '计量箱号',
  `bar_code` varchar(32) NULL COMMENT '条形码',
  `sort_code` varchar(8) NULL COMMENT '电能表类别',
  `type_code` varchar(8) NULL COMMENT '电能表类型，引用代码“电能表类型”，包括：11，感应式-普通型12，感应式-长寿命13，感应式-亚长寿命21，电子式-普通型22，电子式-复费率23，电子式-最大需量24，电子式-多功能25，电子式-预付费31，机电式-复费率32，机电式-最大需量33，机电式-最大需量+复费率34，机电式-普通型35，机电式-单费率',
  `model_code` varchar(8) NULL COMMENT '型号:电能表的型号。001：DD862-4、002：DTSD532、003：DD204-4、004：DTS532、005：DTS532(2)',
  `wiring_mode` varchar(8) NULL COMMENT '接线方式:引用国家电网公司营销管理代码类集:5110.84电能表接线方式分类与代码',
  `volt_code` varchar(8) NULL COMMENT '电压:01： 220V、02：3x380、03：3x380/220V、04：3x100V、05：3x57.7/100V',
  `rated_current` varchar(8) NULL COMMENT '标定电流:引用国家电网公司营销管理代码类集:5110.83电能表标定电流分类与代码',
  `ap_pre_level_code` varchar(8) NULL COMMENT '有功准确度等级:引用国家电网公司营销管理代码类集:5110.79电能表准确度等级分类与代码',
  `rp_pre_level_code` varchar(8) NULL COMMENT '无功准确度等级:引用国家电网公司营销管理代码类集:5110.79电能表准确度等级分类与代码',
  `manufacturer` varchar(32) NULL COMMENT '制造单位:生产厂家',
  `belong_dept` varchar(32) NULL COMMENT '所在单位:电能表当前所在单位',
  `latest_chk_date` date NULL COMMENT '最近检定日期',
  `rp_read_code` varchar(8) NULL COMMENT '无功抄算代码：无功四象限对应的抄表计算代码',
  `wiring_phase` varchar(8) NULL COMMENT '接线相别',
  `pr_org` varchar(32) NULL COMMENT '产权单位:电能表产权归属单位',
  `made_no_int` bigint(20) NULL COMMENT '出厂编号整数值',
  `encryption_type` varchar(8) NULL COMMENT '加密类型【01-加密  02-不加密】',
  `comm_factory` varchar(8) NULL COMMENT '通信模块厂家 对应codetype=negconCommunicationFactory',
  `comm_model_code` varchar(8) NULL COMMENT '通信模块型号 对应codetype=negconCommunicationModel',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_meter_mp_rela` (
  `id` bigint(20) NOT NULL COMMENT '电能表计量点关系标识:本实体记录的唯一标识号',
  `meter_id` bigint(20) NULL COMMENT '电能表标识:本实体记录的唯一标识号，取自营销设备域的电能表信息实体。',
  `mp_id` bigint(20) NULL COMMENT '计量点标识:容器所属的计量点唯一标识号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_meter_read` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识号',
  `meter_id` bigint(20) NULL COMMENT '本实体记录的唯一标识号，取自营销设备域的电能表信息实体。',
  `use_id` bigint(20) NULL COMMENT '计量点用途标识',
  `read_type_code` varchar(8) NULL COMMENT '示数类型，引用营销标准代码集5110.75电能表示数类型分类与代码，并包括：
            需量(尖峰)
            需量(峰)
            需量(平)
            需量(谷)',
  `mr_read` double(12,4) NULL COMMENT '示数:最近一次示数',
  `mr_digit` double(10,6) NULL COMMENT '抄见位数:电能表抄表时的位数，包括01 4.0、02 4.1、03 4.2、04 5.0、05 5.1、06 5.2、07 6.0、08 6.1、09 6.2、10 12.3、11 16.2、12 5.3等',
  `mr_date` datetime NULL COMMENT '最近一次正常抄表日期',
  `mr_pq` bigint(20) NULL COMMENT '最近一次正常抄见电量',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `mp_id` bigint(20) NULL COMMENT '计量点标识',
  `usage_code` varchar(8) NULL COMMENT '电能计量点类型分类与代码',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_meter_read_type` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识号',
  `meter_id` bigint(20) NULL COMMENT '本实体记录的唯一标识号，取自营销设备域的电能表信息实体。',
  `read_type_code` varchar(8) NULL COMMENT '示数类型，引用营销标准代码集5110.75电能表示数类型分类与代码，并包括：
            需量(尖峰)
            需量(峰)
            需量(平)
            需量(谷)',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_mp` (
  `id` bigint(20) NOT NULL COMMENT '容器所属的计量点唯一标识号',
  `tariff_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `sp_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `mp_sect_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `mp_no` varchar(16) NULL COMMENT '用户自己编写的编号，默认跟标识一致',
  `mp_name` varchar(256) NULL COMMENT '计量点名称',
  `mp_addr` varchar(256) NULL COMMENT '计量点地址',
  `type_code` varchar(8) NULL COMMENT '定义计量点的主要分类，包括：01用电客户、02关口等',
  `mp_attr_code` varchar(8) NULL COMMENT '定义计量点的主要性质，包括：01结算、02考核等',
  `usage_type_code` varchar(8) NULL COMMENT '定义计量点的主要用途，引用国家电网公司营销管理代码类集:5110.19电能计量点类型分类与代码（01售电侧结算、02台区供电考核、03线路供电考核、04指标分析、05趸售供电关口、06地市供电关口、07省级供电关口、08跨省输电关口、09跨区输电关口、10跨国输电关口、11发电上网关口......）',
  `side_code` varchar(8) NULL COMMENT '标明计量点所属的具体位置，包括：01变电站内、02变电站外、03高压侧、04低压侧等',
  `volt_code` varchar(8) NULL COMMENT '标明计量点的电压等级，引用国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表，包括：01 10KV、02 110KV、03 220KV、04 35KV、05 220V、06 6KV、07 380V、08 500KV等',
  `app_date` datetime NULL COMMENT '标明计量点申请设立的日期',
  `run_date` datetime NULL COMMENT '投运日期',
  `wiring_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.84电能表接线方式分类与代码（1单相、2三相三线、3三相四线）',
  `meas_mode` varchar(8) NOT NULL,
  `org_no` varchar(32) NULL COMMENT '供电管理单位的代码',
  `switch_no` varchar(32) NULL COMMENT '标明计量点所属的开关编号',
  `mr_sect_no` varchar(32) NULL COMMENT '标明计量点所属的抄表段编号',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `tg_id` bigint(20) NULL COMMENT '台区的唯一标识',
  `exchg_type_code` varchar(8) NULL COMMENT '标明计量点的电量交换对象，包括：01发电企业、02区域电网、03省级企业、04地市企业、05趸售单位等',
  `md_type_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.32电能计量装置分类与代码（1Ⅰ类计量装置、2Ⅱ类计量装置、3Ⅲ类计量装置、4Ⅳ类计量装置、5Ⅴ类计量装置......）',
  `mr_sn` int(11) NULL COMMENT '定义计量点的抄表顺序',
  `mp_sn` int(11) NULL COMMENT '定义计量点的计量工作管理顺序',
  `meter_flag` varchar(8) NULL COMMENT '标明计量点是否安装计量装置，包括：01是、02否',
  `status_code` varchar(8) NULL COMMENT '标明计量点的当前状态，包括：01设立、02在用、03停用、04撤销等',
  `lc_flag` varchar(8) NULL COMMENT '是否安装负控设备，01是、02否',
  `cons_id` bigint(20) NULL COMMENT '用户标识',
  `calc_mode` varchar(8) NULL COMMENT '计量点不具备装备条件，则计费时确定为是定量或者定比或按日协定
             引用国家电网公司营销管理代码类集:5110..21 电量计算方式代码，其值通常为实抄（装表计量）、定比、 定量、按日协定',
  `mp_level` int(11) NULL COMMENT '用于描述计量点在客户计费计量点间的所处联接层次，客户的顶级计量点则计量点级数为1，次级计量点（业务上称为分表或子表）级数为2，依次类推',
  `fqr_value` double(14,6) NULL COMMENT '定量定比值:定量定比值，与电量计算方式代码配合使用：计量点类型为定量、或按日协定时，此值为大于1的整数，计量点类型为定比时，此值为大于0的小于1的小数，计量点类型为实表时，此值无效，统一为0',
  `fr_deduct_flag` varchar(8) NULL COMMENT '当定比比例定在主表和分表的电量差值时，定比抄见电量是定比值乘以主表和分表的电量差值，定比扣减标志用于描述计算该差值时是否需要扣除此计量点的抄见电量。其值为：是、否',
  `deduct_order` int(11) NULL COMMENT '需求中下列情况不需要使用此属性值：
            主表下存在多个同级分表，主表扣减分表电量的扣减顺序为：
            1)	首先扣减被转供户的电量
            2)	其次扣减实抄分表电量
            3)	再次扣减定比定量电量
            此属性用于描述多个相同计量点类型的计量点运算顺序，例如多个定量值，则应指定定量间的顺序，计算主表的实际电量根据顺序扣除分计量点的电量。',
  `tl_share_flag` varchar(8) NULL COMMENT '计量点是否分摊变压器损耗，当为否时，计量点不参与变损电量分摊.其值为：是、否',
  `ll_share_flag` varchar(8) NULL COMMENT '计量点是否分摊线损，当为否时，计量点不参与专线线损电量分摊。其值为：是、否',
  `tl_bill_flag` varchar(8) NULL COMMENT '计量点分摊的变损是否计费，当计量点参与变损分摊但不计费时，实际是供电企业承担了这些计量点的分摊变损。其值为：是、否',
  `ll_bill_flag` varchar(8) NULL COMMENT '计量点分摊的线损是否计费，当计量点参与线损分摊但不计费时，实际是供电企业承担了这些计量点的分摊线损。其值为：是、否',
  `ll_calc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.34 线损计算方式分类与代码
            与有功线损计算值配合使用,用于计量点，其值为：
            1	按定比
            2	按定量',
  `ap_ll_value` double(12,4) NULL COMMENT '有功线损计算值:当计量点按定量或定比计算有功线损时，使用此属性。有功线损计算方式为定量时，则此值需为大于1的整数，为定比时此值为大于0小于1的小数，其他有功线损计算方式此值无效，统一填写0',
  `rp_ll_value` double(12,4) NULL COMMENT '无功线损计算值:当计量点按定量或定比计算无功线损时，使用此属性。按定量计算则此值需为大于1的整数，按定比值时此值为大于0小于1的小数',
  `mp_cap` double(16,6) NULL COMMENT '计量点容量:客户计量点的用电容量，通常用于客户总用电量为零时，则按照此容量值占应分摊计量点容量的比例进行分摊变损线损损耗',
  `ll_share_value` double(12,4) NULL COMMENT '线损分摊协议值:当多个计量点分摊线损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的线损为总线损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `tl_share_value` double(12,4) NULL COMMENT '变损分摊协议值:当多个计量点分摊线损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的变损为总变损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `pt_ap_loss` bigint(20) NULL COMMENT 'PT有功加损:对计量点加的PT有功损耗',
  `pt_rp_loss` bigint(20) NULL COMMENT 'PT无功加损:对计量点加的PT无功损耗',
  `earth_mode` varchar(8) NULL COMMENT '系统中性点接地方式。01：中性点直接接地，02：中性点经消弧线圈接地，03：中性点不接地',
  `poweroff_flag` varchar(8) NULL COMMENT '针对含有多个计量点的费控用户可对需要保电的计量点设置不可停电，默认都可停电，0否、1是；
            如果该用户可停电的计量点都已停电，此费控用户状态为“停电”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `rela_type` varchar(8) NULL COMMENT '计量点关联类型:默认为空，关联普通用户；1为关联发电客户',
  `GPS_LONGITUDE` varchar(32) NULL COMMENT 'GPS经度',
  `GPS_LATITUDE` varchar(32) NULL COMMENT 'GPS纬度',
  `GPS_TYPE` varchar(32) NULL COMMENT 'GPS坐标系： 01GPS坐标，02国标',
  `GPS_SOURCE` varchar(32) NULL COMMENT 'GPS坐标数据来源：01采集回来，02换取设备复制而来',
  `tl_calc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.34 变损计算方式分类与代码
            与有功线损计算值配合使用,用于计量点，其值为：
            1	按定比
            2	按定量',
  `ap_tl_value` double(12,4) NULL COMMENT '有功变损计算值:当计量点按定量或定比计算有功变损时，使用此属性。有功变损计算方式为定量时，则此值需为大于1的整数，为定比时此值为大于0小于1的小数，其他有功变损计算方式此值无效，统一填写0',
  `rp_tl_value` double(12,4) NULL COMMENT '无功变损计算值:当计量点按定量或定比计算无功变损时，使用此属性。按定量计算则此值需为大于1的整数，按定比值时此值为大于0小于1的小数',
  `meter_loc` varchar(256) NULL COMMENT '装表位置',
  `meter_loc_coordinates` varchar(256) NULL COMMENT '装表位置坐标',
  `phase_code` varchar(8) NULL COMMENT '接入相别',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_mp_info` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `mp_id` bigint(20) NULL COMMENT '关联计量点，本实体记录的唯一标识，产生规则为流水号',
  `cat_prc_code` varchar(16) NULL COMMENT '目录电价编码',
  `rela_prc_code` varchar(16) NOT NULL COMMENT '输配电价编码',
  `chg_desc` varchar(8) NULL COMMENT '01新装02变更03保留04拆除',
  `create_time` datetime NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NOT NULL,
  `update_user` varchar(32) NULL,
  `cons_id` bigint(20) NULL COMMENT '用户id',
  `market_user_id` bigint(20) NULL COMMENT '市场化客户id',
  `effect_ym` varchar(6) NULL COMMENT '生效年月',
  `expiry_ym` varchar(6) NULL COMMENT '失效年月',
  `ts_flag` int(11) NULL COMMENT '是否执行峰谷',
  `user_chg_desc` varchar(256) NULL COMMENT '用户变更说明',
  `effect_date` date NULL COMMENT '用户信息生效日期',
  `expiry_date` date NULL COMMENT '用户信息失效日期',
  `settlement_type` varchar(36) NULL COMMENT '交易品种',
  `register_date` date NULL COMMENT '注册时间',
  `xh_flag` varchar(6) NULL COMMENT '交易品种',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_mp_it_rela` (
  `id` bigint(20) NULL COMMENT '互感器计量点关系标识:本实体记录的唯一标识号',
  `it_id` bigint(20) NOT NULL COMMENT '互感器标识:本实体记录的唯一标识号，取自营销设备域的互感器信息实体',
  `mp_id` bigint(20) NOT NULL COMMENT '计量点标识:容器所属的计量点唯一标识号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`it_id`, `mp_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_mp_use` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识号',
  `mp_id` bigint(20) NULL COMMENT '容器所属的计量点唯一标识号',
  `usage_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.19电能计量点类型分类与代码（01售电侧结算、02台区供电考核、03线路供电考核、04指标分析、05趸售供电关口、06地市供电关口、07省级供电关口、08跨省输电关口、09跨区输电关口、10跨国输电关口、11发电上网关口......）',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_payment_rela` (
  `id` bigint(20) NOT NULL COMMENT '支付关系唯一标识,产生规则为流水号',
  `acct_id` bigint(20) NULL COMMENT '账户标识:本实体记录的唯一标识',
  `cons_id` bigint(20) NULL COMMENT '用户标识:本实体记录的唯一标识',
  `pay_agreement_no` varchar(32) NULL COMMENT '确定支付关系的收费协议的编号，如多户使用一个帐户付费签署的收费协议的编号。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_ps` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `sp_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `ps_no` varchar(32) NULL COMMENT '电源外部的唯一标识',
  `cons_id` bigint(20) NULL COMMENT '考虑到供电电源和用电客户关联的性能，冗余放置用户标识',
  `type_code` varchar(8) NULL COMMENT '电源的类型
            01 公变、02 专变、03 专线、04 共用专变',
  `phase_code` varchar(8) NULL COMMENT '电源的相数分类
            引用国家电网公司营销管理代码类集:5110.12电源相数分类与代码
            单相电源，三相电源',
  `subs_id` bigint(20) NULL COMMENT '供电路径上的变电站的标识,如果所表示的电源的电源类型是专线，则变电站标识必须选择，且线路标识和台区标识不能选择，其下的线路和台区连接情况查询电网域相关实体关系。',
  `line_id` bigint(20) NULL COMMENT '供电路径上的线路的标识，如果所表示的电源的电源类型是专变，则线路标识必须选择，且变电站标识和台区标识不能选择，其相关的变电站和台区连接情况查询电网域相关实体关系。',
  `tg_id` bigint(20) NULL COMMENT '供电路径上台区的标识，如果所表示的电源的电源类型是公变或共用专变，则台区标识必须选择，且变电站标识和线路标识不能选择，其相关的变电站和线路连接情况查询电网域相关实体关系。',
  `ps_volt` varchar(8) NULL COMMENT '电源的供电电压',
  `ps_cap` double(16,6) NULL COMMENT '供电容量:本电源提供的可供本用电用户使用的容量',
  `ps_attr` varchar(8) NULL COMMENT '电源的性质分类，
            引用国家电网公司营销管理代码类集:5110.17电源用途分类与代码，包括：主供电源，备用电源，保安电源、常用互为备用',
  `linein_mode` varchar(8) NULL COMMENT '线路的进线方式
            引用国家电网公司营销管理代码类集:5110.18线路敷设方式分类与代码
            架空，电缆直埋，电缆架空，电缆桥架，电缆隧道',
  `linein_pole_no` varchar(32) NULL COMMENT '电源的进线杆的编号',
  `lv_box_no` varchar(32) NULL COMMENT '低压电源的接线箱号，仅低压电源时使用',
  `pr_point` varchar(256) NULL COMMENT '电源路进上的产权分界点的说明
            01 接户线用户端最后支持物、02 用户厂界外第一断路器或第一支持物、03 用户配电室前的第一断路器或第一支持物、用户厂界外第一基电杆、04 用户变电站外第一基电杆、05 公用线路分支杆、06 专用线路接引的公用变电站外第一基电杆、07 电能表出线20cm、08 最后一个支持物',
  `protect_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.14电源保护方式分类与代码
            电源的保护方式分类
            10KV及以上高压客户开关保护(客户侧、电源侧)，10KV及以上高压客户自落熔丝保护(电源测))，低压客户开关保护(客户侧) ，低压客户熔丝保护(电源侧，其它',
  `run_mode` varchar(8) NULL COMMENT '电源的运行方式
            01 冷备，02 热备，03 同时运行',
  `relay_protect_mode` varchar(8) NULL COMMENT '电源的继电保护类型
            01 瓦斯保护纵,02 差动保护,03 电流和电压保护,04 零序保护,05 过负荷保护',
  `remark` varchar(256) NULL COMMENT '电源的其他情况说明',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `LINEIN_POLE_ID` bigint(16) NULL,
  `in_len` double NULL COMMENT '进线的长度（从受电点到电源点的进线长度）',
  `return_circuit_num` varchar(8) NULL COMMENT '电源回路数目',
  `outlet_switch` varchar(64) NULL COMMENT '出口开关名称',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_rca_cons` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `CONS_ID` bigint(20) NOT NULL COMMENT 'm_c_cons的主键id',
  `CONS_NO` varchar(16) NOT NULL COMMENT '用电客户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `ORG_NO` varchar(16) NOT NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `RCA_FLAG` varchar(8) NULL COMMENT '描述是否为远程实时费控用户，0否、1是',
  `BASE_TACTIC_NO` varchar(16) NULL COMMENT '基准策略编号',
  `AGRE_PRC_FLAG` varchar(8) NULL COMMENT '描述是否按协议电价进行电费计算，0否、1是',
  `AGREEMENT_PRC` double(10,6) NULL COMMENT '与用户协商确定的费控计算算电价。',
  `CONS_STATUS` varchar(8) NULL COMMENT '费控用户的状态，01正常、02预警、03停电；04部分停电
            对照《CD02-SGPMSS营销代码标准设计说明书(第二篇 第二册).doc》中标准码“费控用户状态”。',
  `EFFECT_DATE` datetime NULL COMMENT '费控用户的注册时间',
  `WARN_MDOE` varchar(8) NULL COMMENT '费控用户确定的预警处理方式，01催缴通知、02预收代扣；
            对照《CD02-SGPMSS营销代码标准设计说明书(第二篇 第二册).doc》中标准码“费控预警处理方式”。',
  `PD_VALUE` double(18,2) NULL COMMENT '与用户协商后确定的代扣金额',
  `POWEROFF_MDOE` varchar(8) NULL COMMENT '费控用户确定的停电方式，01审批停电、02自动停电；
            对照《CD02-SGPMSS营销代码标准设计说明书(第二篇 第二册).doc》中标准码“费控停电方式”。',
  `POWERON_MDOE` varchar(8) NULL COMMENT '费控用户确定的复电方式，01安全复电、02自动复电；
            对照《CD02-SGPMSS营销代码标准设计说明书(第二篇 第二册).doc》中标准码“费控复电方式”。',
  `REMARK` varchar(256) NULL COMMENT '描述费控用户相关信息的记录，如设置协议电价计算的原因、部分停电的原因等',
  `ROUND_FLAG` varchar(8) NULL COMMENT '是否是按轮次停复电的用户：描述该用户是否需要按轮次停复电 1是 ， 0 否',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_rca_cons_remind` (
  `id` bigint(20) NOT NULL COMMENT '主键id',
  `cons_id` bigint(20) NULL COMMENT '用户标识',
  `cons_no` varchar(16) NULL COMMENT '客户外部标识，产生规则为流水号',
  `org_no` varchar(16) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `remind_code` varchar(8) NULL COMMENT '提醒代码：
            0601	指定日期提醒
            060201	月阶梯第二阶
            060202	月阶梯第三阶
            060203	年阶梯 第二阶
            060204	年阶梯 第三阶
            0603	按用电量提醒 
            0604	按电费提醒
            0605	可用余额提醒',
  `remind_value` varchar(8) NULL COMMENT '按日期日系： 日期格式：DD(08 代表每月8号)
            按电量提醒：电量值
            按电费提醒：电费值',
  `remind_mode` varchar(8) NULL COMMENT '提醒的接收方式 编码如下：
            01 电话  02 短信 03 EMAIL 04传真',
  `remind_obj` varchar(64) NULL COMMENT '具体的联系方式： 01电话号码、02邮件地址、03传真号码',
  `remind_oper` varchar(96) NULL COMMENT '维护人员',
  `app_date` datetime NULL COMMENT '用户提醒的受理时间',
  `data_src` varchar(8) NULL COMMENT '提醒数据的来源
            01 95598订阅  
            02 柜台受理',
  `start_date` datetime NULL COMMENT '生效日期',
  `end_date` datetime NULL COMMENT '失效日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新人员',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_run_other_dev` (
  `id` bigint(20) NOT NULL COMMENT '本实体唯一标识',
  `equip_id` bigint(20) NULL COMMENT '其他设备唯一标识号，取自营销设备域的其他设备信息实体',
  `equip_type_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.64营销技术装备类别分类与代码',
  `inst_loc` varchar(256) NULL COMMENT '其他设备安装的物理位置',
  `inst_date` datetime NULL COMMENT '其他设备安装的安装日期（也即运行日期）',
  `rela_type` varchar(8) NULL COMMENT '关联类型：计量点、采集点、电能表、……',
  `rela_id` bigint(20) NULL COMMENT '如果关联类型为计量点，则关联标识为计量点标识，……',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_sp` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `sp_name` varchar(256) NULL COMMENT '受电点的名称',
  `type_code` varchar(8) NULL COMMENT '受电点的类型
            引用国家电网公司营销管理代码类集:5110.11受电点类型分类与代码
            变电站，配电站，箱式变，柱式变，地埋变等',
  `interlock_mode` varchar(8) NULL COMMENT '电源之间的联锁方式
            01 电气联锁、02 机械联锁、03 机械和电子联锁',
  `equip_loc` varchar(256) NULL COMMENT '电源之间联锁装置的位置',
  `ps_switch_mode` varchar(8) NULL COMMENT '电源之间的切换方式
            01 手动、02 自动',
  `sp_remark` varchar(256) NULL COMMENT '受电点其他信息描述',
  `ps_num_code` varchar(8) NULL COMMENT '受电点的接入电源的数目
            引用国家电网公司营销管理代码类集:5110.13电源数目分类与代码
            单电源，双电源，多电源',
  `lock_mode` varchar(8) NULL COMMENT '受电点的自备电源的闭锁方式代码
            引用国家电网公司营销管理代码类集:5110.40自备发电机闭锁方式代码
            机械，电磁，电子，九线闸，其它',
  `spare_power_cap` double(16,6) NULL COMMENT '自备电源容量:自备电源的总容量',
  `spare_power_flag` varchar(8) NULL COMMENT '受电点的是否有自备电源
            引用国家电网公司营销管理代码类集:5110.16有无自备电源分类与代码
            无自备电源，有自备电源',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `main_wiring_mode` varchar(8) NULL COMMENT '电气主接线的主要型式：桥形接线、外桥接线、单母线、单母线分段、双母线、线路变压器组',
  `rpc_cap` double(16,6) NULL COMMENT '无功补偿：要求用户安装无功补偿装置的容量',
  `RUN_STATUS_CODE` varchar(8) NULL COMMENT '运行状态:01 运行、02  停用、03 拆除、04暂停少量用电',
  `ps_contact_mode` varchar(8) NULL COMMENT '电源联络方式  01 高压联络  02 低压联络',
  `ups_cap` double NULL COMMENT '不间断电源容量',
  `lowest_power_factor` double NULL COMMENT '高峰时功率因数最低值',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_tran_chg` (
  `id` bigint(20) NOT NULL COMMENT '变更变压器记录标识',
  `equip_id` bigint(20) NULL COMMENT '设备的唯一标识，变更的时候用于对应线损模型中的变压器唯一标识',
  `type_code` varchar(8) NULL COMMENT '区分是变压器还是高压电动机
            01 变压器，02 高压电动机',
  `name` varchar(256) NULL COMMENT '设备的名称',
  `inst_addr` varchar(256) NULL COMMENT '设备的安装地址',
  `inst_date` datetime NULL COMMENT '设备的安装日期',
  `plate_cap` double(16,6) NULL COMMENT '铭牌容量:设备的铭牌容量',
  `first_run_date` datetime NULL COMMENT '设备首次运行的日期',
  `exec_date` datetime NULL COMMENT '变压器变更的执行日期，对应变更说明，具有不同意义，如变压器变更说明为停用，则对应暂停日期',
  `ms_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.17电源用途分类与代码',
  `run_status_code` varchar(8) NULL COMMENT '本次变更前的运行状态
            01 运行、02  停用、03 拆除',
  `special_flag` varchar(8) NULL COMMENT '表示是专用变压器还是公用变压器
            01 专用 ，02 公用',
  `rp_tl_value` double(12,4) NULL COMMENT '无功变损协议值:用于协议值法计算变损',
  `ap_tl_value` double(12,4) NULL COMMENT '有功变损协议值:用于协议值法计算变损',
  `ts_no` varchar(16) NULL COMMENT '通过变损编号关联设备的损耗标准',
  `tl_alg_flag` varchar(8) NULL COMMENT '变损算法标志：公式法、查表法、协议值 . 引用 5110.30 营销代码标准 第30部分 变损计算方式分类与代码',
  `chg_date` datetime NULL COMMENT '产生变更数据的时间',
  `chg_desc` varchar(8) NULL COMMENT '定价策略变更说明，新增，保留，变更，取消',
  `tg_id` bigint(20) NULL COMMENT '编译器所属台区的唯一标识，用于关联台区',
  `app_no` varchar(16) NULL COMMENT '工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `ym` varchar(6) NULL COMMENT '电费年月（更新电费计算标识的同时填写电费年月），方便清除历史数据到历史表中',
  `plan_resume_date` date NULL COMMENT '计划恢复日期:设备申请的计划恢复日期，如暂停或临时减容业务时，指本条设备的计划恢复的日期',
  `calc_id` bigint(20) NULL COMMENT '计算标识',
  `chg_type` varchar(8) NULL COMMENT '变更分类：用于区分普通表与智能表，抄表结算与购电结算等不同种类的变更',
  `cons_id` bigint(20) NULL COMMENT '用电客户唯一标识',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_c_vat` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `vat_name` varchar(256) NULL COMMENT '增值税客户的单位名称',
  `vat_no` varchar(32) NULL COMMENT '增值税客户的增值税号',
  `vat_acct` varchar(32) NULL COMMENT '增值税客户的增值税相关的银行帐号',
  `bank_code` varchar(56) NULL COMMENT '增值税客户的增值税相关的银行代码',
  `reg_addr` varchar(256) NULL COMMENT '增值税客户的增值税相关的单位注册地址',
  `org_no` varchar(32) NULL COMMENT '供电单位编号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `mobile` varchar(32) NULL COMMENT '联系电话',
  `note_type_code` varchar(8) NULL COMMENT '用电客户每月电费默认打印的票据类型，引用国家电网公司营销管理代码类集:5110.107票据类型，普通发票，增值税发票，收据，无',
  `bgn_date` date NULL COMMENT '开征起始日期',
  `end_date` date NULL COMMENT '开征终止日期',
  `vat_type` varchar(3) NULL COMMENT '增值税类型（01：个人，02：单位）',
  `email` varchar(200) NULL COMMENT '邮箱',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_d_it` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `pr_org` varchar(32) NULL COMMENT '互感器产权归属单位',
  `belong_dept` varchar(32) NOT NULL COMMENT '互感器当前所在单位',
  `contract_id` bigint(20) NULL COMMENT '订货合同编号,用来与订货合同实体进行关联',
  `rcv_id` bigint(20) NULL COMMENT '到货接收的ID',
  `lot_no` varchar(32) NULL COMMENT '生产批次',
  `bar_code` varchar(32) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.66互感器编号规则',
  `asset_no` varchar(32) NULL COMMENT '资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '厂家印制的编号',
  `sort_code` char(2) NULL COMMENT '互感器类别。01电流互感器/02电压互感器/03组合互感器',
  `type_code` char(2) NULL COMMENT '互感器类型。01干式/02浇注式/03油浸式',
  `model_code` varchar(20) NULL COMMENT '电能表的型号。001：DD862-4、002：DTSD532、003：DD204-4、004：DTS532、005：DTS532(2)',
  `meas_principle_code` char(2) NULL COMMENT '互感器原理。 引用国家电网公司营销管理代码类集:5110.80互感器原理代码',
  `insulation_mode` char(2) NULL COMMENT '绝缘方式',
  `winding_config_code` varchar(32) NULL COMMENT '绕组配置',
  `manufacturer` varchar(16) NULL COMMENT '生产厂家',
  `made_date` date NULL COMMENT '出厂日期',
  `rv_code` varchar(8) NULL COMMENT '额定电压，引用代码“电压等级”',
  `rated_freq_code` varchar(8) NULL COMMENT '额定频率',
  `pf` char(3) NULL COMMENT '功率因数:互感器功率因数。001：0.8、002：1',
  `cap` char(2) NULL COMMENT '容量:互感器容量。01：1、02：2、03：2.5、04：5、05：6',
  `rc_ratio_code` varchar(6) NULL COMMENT '额定电流变比。引用国家电网公司营销管理代码类集:5110.76电流互感器变比分类与代码',
  `snd_rv_code` varchar(3) NULL COMMENT '额定二次电流。01：1A、02：5A',
  `fst_rc_code` char(3) NULL COMMENT '额定一次电流。01：1A、02：5A',
  `ta_rated_snd_load` char(2) NULL COMMENT 'TA额定二次负荷:电流互感器额定二次负荷。01：5、02：25、03：40、04：15、05：50',
  `ta_light_load` char(2) NULL COMMENT 'TA轻载负荷:电流互感器轻载负荷。01：2.5、02：3.75、03：5、04：6.25、05：7.5',
  `ta_pre_code` char(2) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.81互感器准确度等级分类与代码',
  `ta_turns` smallint(6) NULL COMMENT '电流互感器互感器穿心匝数',
  `volt_ratio_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.77电压互感器变比分类与代码',
  `tv_rated_snd_load` char(2) NULL COMMENT 'TV额定二次负荷:电压互感器额定二次负荷。01：5、02：25、03：40、04：15、05：50',
  `tv_light_load` char(2) NULL COMMENT 'TV轻载负荷:电压互感器轻载负荷。01：2.5、02：3.75、03：5、04：6.25、05：7.5',
  `tv_pre_code` char(2) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.81互感器准确度等级分类与代码',
  `tv_turns` smallint(6) NULL COMMENT '电压互感器互感器穿心匝数',
  `eqip_prc` double(16,6) NULL COMMENT '设备单价:设备单价',
  `doc_creator_no` varchar(32) NULL COMMENT '互感器建挡人',
  `doc_create_date` datetime NULL COMMENT '电能表建档时间',
  `chk_date` date NULL COMMENT '最近检定日期',
  `rotate_cycle` int(11) NULL COMMENT '轮换周期',
  `discard_reason` varchar(256) NULL COMMENT '用于报废申请分类',
  `descard_date` date NULL COMMENT '报废日期',
  `pr_code` char(2) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.70电能计量设备产权代码',
  `new_flag` int(11) NULL COMMENT '用于区分新表标志，1是、0否',
  `erp_batch_no` varchar(32) NULL COMMENT 'ERP提供的·物料号',
  `cur_status_code` char(3) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.72互感器设备状态分类与代码',
  `wh_id` bigint(20) NULL COMMENT '库房标识',
  `wh_area_id` bigint(20) NULL COMMENT '库区标识',
  `store_area_id` bigint(20) NULL COMMENT '存放区标识',
  `store_loc_id` bigint(20) NULL COMMENT '储位标识',
  `box_bar_code` varchar(32) NULL COMMENT '周转箱条形码',
  `wiring_mode` char(2) NULL COMMENT '接线方式：三相三线、三相四线',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `frst_wiring_mode` varchar(32) NULL COMMENT '一次接线方式',
  `snd_wiring_mode` varchar(32) NULL COMMENT '二次接线方式',
  `equip_code_id` bigint(20) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_d_lc_equip` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `asset_no` varchar(32) NULL COMMENT '资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '厂家印制的编号',
  `lot_id` bigint(20) NULL COMMENT '负控设备的到货批次',
  `model_code` varchar(8) NULL COMMENT '终端厂家生产各类终端的标识。',
  `type_code` char(2) NULL COMMENT '负控设备类型。01：负荷管理终端、02：客户电能量终端、03：配变终端、04：配变监控终端、05：低压集中器、06：低压采集终端、07：采集模块。',
  `manufacturer` varchar(16) NULL COMMENT '生产厂家',
  `coll_mode` char(2) NULL COMMENT '上行通信方式 codetype=cpTypeCode',
  `made_date` varchar(20) NULL COMMENT '出厂日期',
  `pr_org` varchar(32) NULL COMMENT '负控设备的产权单位编号',
  `dept_no` varchar(32) NULL COMMENT '管理失压仪的单位',
  `remove_operator_no` varchar(8) NULL COMMENT '拆回负控设备的人员编号',
  `rmv_date` date NULL COMMENT '拆表日期',
  `doc_creator_no` varchar(32) NULL COMMENT '建档人',
  `doc_create_date` datetime NULL COMMENT '建档日期',
  `installer_no` varchar(16) NULL COMMENT '安装人',
  `checker_no` varchar(32) NULL COMMENT '校验人员编号',
  `inst_date` date NULL COMMENT '装表日期',
  `chk_date` date NULL COMMENT '校验日期',
  `descard_operator_no` varchar(16) NULL COMMENT '报废人',
  `descard_date` date NULL COMMENT '报废日期',
  `cur_status_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.73采集终端状态分类及代码',
  `person_resp_no` varchar(32) NULL COMMENT '责任人编号',
  `tel` varchar(32) NULL COMMENT '责任人的电话号码',
  `mp_id` bigint(20) NULL COMMENT '与计量点建立关联',
  `life_time` int(11) NULL COMMENT '使用的最长年限',
  `remark` varchar(256) NULL COMMENT '备注',
  `deliver_time` timestamp NOT NULL COMMENT '投运的时间',
  `deliver_remark` varchar(256) NULL COMMENT '投运备注',
  `box_bar_code` varchar(32) NULL COMMENT '周转箱条形码',
  `store_loc_id` bigint(20) NULL COMMENT '储位编号',
  `wh_id` bigint(20) NULL COMMENT '库房编号',
  `wh_area_id` bigint(20) NULL COMMENT '库区编号',
  `store_area_id` bigint(20) NULL COMMENT '存放区编号',
  `attach_meter_flag` int(11) NULL COMMENT '是否附属于电能表：如果为否，则为普通终端，否则是一个依附于电能表的虚拟资产，该条记录的资产编号等于电能表的资产编号。',
  `carrier_wave_id` bigint(20) NULL COMMENT '跟载波模块属性实体关联的标识',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `bar_code` varchar(32) NULL COMMENT '条形码',
  `wiring_mode` varchar(8) NULL COMMENT '接线方式,引用国家电网公司营销管理代码类集:5110.84电能表接线方式分类与代码（1单相、2三相三线、3三相四线）',
  `new_flag` varchar(8) NULL COMMENT '用于区分新表标志，01是、02否',
  `erp_batch_no` varchar(32) NULL COMMENT 'ERP提供的·物料号',
  `max_485_aphs` mediumint(9) NULL COMMENT '最大485接入路数',
  `max_pulse_aphs` mediumint(9) NULL COMMENT '最大脉冲路数',
  `max_remote_aphs` mediumint(9) NULL COMMENT '最大遥控路数',
  `max_telesi_aphs` mediumint(9) NULL COMMENT '最大遥信路数',
  `equip_code_id` bigint(20) NULL COMMENT '设备码',
  `baudrate_code` varchar(8) NULL COMMENT '波特率',
  `rcv_id` bigint(20) NULL COMMENT '到货接收的id,用来与到货信息实体进行关联',
  `contract_id` bigint(20) NULL COMMENT '订货合同编号，用来与订货合同实体进行关联',
  `pr_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.70电能计量设备产权代码',
  `comm_mode` varchar(8) NULL COMMENT '通讯方式',
  `DELIVER_DATE` date NULL COMMENT '投运时间:投运的时间',
  `made_no_int` bigint(20) NULL COMMENT '出厂编号整数值',
  `comm_factory` varchar(8) NULL COMMENT '通信模块厂家 对应codetype=negconCommunicationFactory',
  `comm_model_code` varchar(8) NULL COMMENT '通信模块型号 对应codetype=negconCommunicationModel',
  `coll_mode_down` char(2) NULL COMMENT '下行通信方式 对应codeType=collModeDown',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_d_lc_equip_ext` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `org_no` varchar(32) NULL COMMENT '资产管理单位',
  `tmnl_access_level` varchar(8) NULL COMMENT '多级接入方式',
  `low_password` varchar(32) NULL COMMENT '低级密码',
  `soft_version` varchar(32) NULL COMMENT '软件版本',
  `hand_version` varchar(32) NULL COMMENT '高级版本',
  `comm_pro` varchar(8) NULL COMMENT '通讯规约',
  `volt_code` varchar(8) NULL COMMENT '电压',
  `current_code` varchar(8) NULL COMMENT '电流',
  `ser_password` varchar(32) NULL COMMENT '高级密码',
  `lc_station_no` varchar(32) NULL COMMENT '电台编号',
  `lc_stat_model` varchar(8) NULL COMMENT '电台型号',
  `local_comm_mode` varchar(8) NULL COMMENT '本地通讯方式',
  `local_chip_manu` varchar(8) NULL COMMENT '芯片厂家',
  `local_chip_mode` varchar(8) NULL COMMENT '芯片型号',
  `local_comm_stand` varchar(8) NULL COMMENT '本地通讯标准',
  `local_comm_mac` varchar(64) NULL COMMENT '通讯地址Mac',
  `carr_freq` varchar(8) NULL COMMENT '载波中心频率',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `curret_code` varchar(8) NULL COMMENT '电流',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_d_meter` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `area_code` varchar(16) NULL COMMENT '电能表的地区代码',
  `pr_org` varchar(32) NULL COMMENT '互感器产权归属单位',
  `belong_dept` varchar(32) NOT NULL COMMENT '互感器当前所在单位',
  `contract_id` bigint(20) NULL COMMENT '订货合同编号,用来与订货合同实体进行关联',
  `rcv_id` bigint(20) NULL COMMENT '到货接收的ID',
  `bar_code` varchar(32) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.66互感器编号规则',
  `lot_no` varchar(32) NULL COMMENT '生产批次',
  `asset_no` varchar(32) NULL COMMENT '资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '厂家印制的编号',
  `sort_code` char(2) NULL COMMENT '电能表类别，引用代码“电能表类别”，包括：01，有功表02，无功表03，多功能表04，复费率表05，需量表06，预付费表07，长寿命技术表08，亚长寿命技术表09，有功+无功表',
  `type_code` varchar(4) NULL COMMENT '电能表类型，引用代码“电能表类型”，包括：11，感应式-普通型12，感应式-长寿命13，感应式-亚长寿命21，电子式-普通型22，电子式-复费率23，电子式-最大需量24，电子式-多功能25，电子式-预付费31，机电式-复费率32，机电式-最大需量33，机电式-最大需量+复费率34，机电式-普通型35，机电式-单费率',
  `model_code` varchar(8) NULL COMMENT '电能表的型号。001：DD862-4、002：DTSD532、003：DD204-4、004：DTS532、005：DTS532(2)',
  `wiring_mode` char(2) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.84电能表接线方式分类与代码',
  `volt_code` varchar(8) NULL COMMENT '01： 220V、02：3x380、03：3x380/220V、04：3x100V、05：3x57.7/100V',
  `rated_current` char(5) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.83电能表标定电流分类与代码',
  `overload_factor` char(2) NULL COMMENT '电能表过载倍数。01：1、02：1.2、03：1.5、04：2、05：2.5',
  `ap_pre_level_code` char(2) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.79电能表准确度等级分类与代码',
  `rp_pre_level_code` char(2) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.79电能表准确度等级分类与代码',
  `meter_digits` double(10,6) NULL COMMENT '电能表示数位数，采用n.d形式。n为整数部分位数，d为小数部分位数。',
  `ts_digits` double(10,6) NULL COMMENT '分时示数位数，采用n.d形式。n为整数部分位数，d为小数部分位数。',
  `const_code` varchar(4) NULL COMMENT '电能表常数。01：30、02：40、03：50、04：60、05：80、06：100',
  `rp_constant` varchar(4) NULL COMMENT '电能表常数。01：30、02：40、03：50、04：60、05：80、06：100',
  `manufacturer` varchar(8) NULL COMMENT '生产厂家',
  `made_date` varchar(20) NULL COMMENT '出厂日期',
  `eqip_prc` double(16,6) NULL COMMENT '设备单价:设备单价',
  `self_factor` mediumint(6) unsigned NULL COMMENT '电能表自身倍率',
  `both_way_calc` int(11) NULL COMMENT '01是/02否',
  `prepay_flag` int(11) NULL COMMENT '01是/02否',
  `multirate_falg` int(11) NULL COMMENT '01是/02否',
  `demand_meter_flag` int(11) NULL COMMENT '01是/02否',
  `harmonic_meas_falg` int(11) NULL COMMENT '01是/02否',
  `cc_prevent_flag` int(11) NULL COMMENT '01是/02否',
  `pulse_constant_code` varchar(16) NULL COMMENT '脉冲常数',
  `pulse_amplitude_code` varchar(16) NULL COMMENT '脉冲幅值',
  `pulse_sort_code` varchar(8) NULL COMMENT '脉冲类别',
  `freq_code` char(2) NULL COMMENT '频率',
  `con_mode` char(2) NULL COMMENT '接入方式(01：直接接入,02：经互感器接入)',
  `reading_type_code` char(2) NULL COMMENT 'A：最大需量+正向有功及分时+反向有功及分时+无功四象限、B：最大需量+正向有功及分时+无功感容、C：正向有功及分时+无功感容、D：正向有功及分时、E：正向有功+无功感容、F：有功、G：无功',
  `meter_usage` char(2) NULL COMMENT '使用用途：01：GPRS、02：GSM、03：网络表、04：数据采集表',
  `meas_theory` char(2) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.78电能表原理代码',
  `bearing_struc` char(2) NULL COMMENT '轴承结构：01：单宝石、02：双宝石、03：磁推、04：磁悬、05：磁推+磁悬、06：全电子',
  `ci` char(2) NULL COMMENT '通讯接口：01：232、02：485、03：232+485、04：双485、05：无',
  `relay_joint` char(2) NULL COMMENT '继电器接点：01：常开、 02：常闭 、03：常开+常闭',
  `elec_meas_disp_flag` int(11) NULL COMMENT '电测量显示：1：显示、0：不显示',
  `vl_flag` int(11) NULL COMMENT '失压判断 ：1：有、0：无',
  `cl_flag` int(11) NULL COMMENT '失流判断：1：有、0：无',
  `anti_phase_flag` int(11) NULL COMMENT '逆相序判断：1：有、0：无',
  `super_power_flag` int(11) NULL COMMENT '超功率：1：有、0：无',
  `load_curve_flag` int(11) NULL COMMENT '负荷曲线：1：有、0：无',
  `poweroff_mr_flag` int(11) NULL COMMENT '停电抄表：1：有、0：无',
  `infrared_flag` int(11) NULL COMMENT '红外抄表：1：有、0：无',
  `doc_type_code` char(2) NULL COMMENT '01：转接，02：正常，03：维护',
  `latest_chk_date` date NULL COMMENT '最近检定日期',
  `inst_date` date NULL COMMENT '装表时间',
  `rmv_date` date NULL COMMENT '拆表日期',
  `rotate_cycle` int(11) NULL COMMENT '轮换周期',
  `discard_reason` varchar(256) NULL COMMENT '用于报废申请分类',
  `descard_date` date NULL COMMENT '报废日期',
  `pr_code` char(2) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.70电能计量设备产权代码',
  `handover_dept` varchar(32) NULL COMMENT '移交单位',
  `handover_date` date NULL COMMENT '移交日期',
  `cur_status_code` char(3) NULL COMMENT '电能表当前状态，引用代码“电能表资产状态分类”。',
  `borrow_flag` int(11) NULL COMMENT '1：是、0：否',
  `new_flag` int(11) NULL COMMENT '用于区分新表标志，1是、0否',
  `erp_batch_no` varchar(32) NULL COMMENT 'ERP提供的·物料号',
  `remark` varchar(256) NULL COMMENT '备注',
  `wh_id` bigint(20) NULL COMMENT '库房标识',
  `wh_area_id` bigint(20) NULL COMMENT '库区标识',
  `store_area_id` bigint(20) NULL COMMENT '存放区标识',
  `store_loc_id` bigint(20) NULL COMMENT '储位标识',
  `box_bar_code` varchar(32) NULL COMMENT '周转箱条形码',
  `doc_creator_no` varchar(32) NULL COMMENT '电能表建挡人',
  `doc_create_date` datetime NULL COMMENT '电能表建档时间',
  `baudrate_code` varchar(16) NULL COMMENT '不同的电能表的波特率是不同的',
  `meter_close_mode` char(2) NULL COMMENT '卡表跳闸方式：资产基本属性。内跳、外跳',
  `register_mode` char(2) NULL COMMENT '计度器方式：反向止逆，双向正走、正反走',
  `disp_mode` char(2) NULL COMMENT '显示方式：液晶、计度器、数码管',
  `hard_ver` varchar(32) NULL COMMENT '不同的时期，硬件版本不同。对于产品的质量分析有意义',
  `soft_ver` varchar(32) NULL COMMENT '不同的时期，软件版本不同。对于产品的质量分析有意义',
  `comm_prot_code` varchar(4) NULL COMMENT '通讯规约：645、…',
  `rs485_route_qty` smallint(6) NULL COMMENT 'RS485路数（例如：485路数）：1、2',
  `comm_mode` varchar(8) NULL COMMENT '通讯方式：485、gprs、红外……',
  `attachequip_type_code` varchar(8) NULL COMMENT '附属设备分类：集抄设备、负控设备等',
  `carrier_wave_id` bigint(20) NULL COMMENT '跟载波模块属性实体关联的标识',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `address_code` varchar(32) NULL COMMENT '表地址码',
  `equip_code_id` bigint(20) NULL COMMENT '设备码',
  `carri_freq` varchar(8) NULL COMMENT '载波中心频率',
  `chip_manufacturer` varchar(8) NULL COMMENT '芯片厂家',
  `chip_model_code` varchar(8) NULL COMMENT '芯片型号',
  `BATCH_NO` varchar(32) NULL COMMENT '运行抽检的批量号',
  `PASS_KEY` varchar(8) NULL COMMENT '密钥',
  `cpu_type` varchar(8) NULL COMMENT 'CPU卡规范',
  `init_fee` decimal(18,2) NULL COMMENT '电费预置金额',
  `commumn_port` bigint(20) NULL COMMENT '通讯端口',
  `is_remote_param` char(4) NULL COMMENT '远程改参',
  `is_pull_and_close` char(4) NULL COMMENT '远程拉合闸',
  `is_remote_send` char(4) NULL COMMENT '远程充值',
  `made_no_int` bigint(20) NULL COMMENT '出厂编号整数值',
  `encryption_type` varchar(8) NULL COMMENT '加密类型【01-加密  02-不加密】',
  `comm_factory` varchar(8) NULL COMMENT '通信模块厂家 对应codetype=negconCommunicationFactory',
  `comm_model_code` varchar(8) NULL COMMENT '通信模块型号 对应codetype=negconCommunicationModel',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_d_other_dev` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `pr_org_no` varchar(32) NULL COMMENT '产权单位:用于记录设备的产权归属单位',
  `belong_dept` varchar(32) NULL COMMENT '所在单位:其他资产当前所在单位',
  `lot_no` varchar(32) NULL COMMENT '生产批次:其它资产生产批次',
  `equip_categ` varchar(8) NOT NULL COMMENT '设备类别:引用国家电网公司营销管理代码类集:5110.64营销技术装备类别分类与代码',
  `asset_no` varchar(32) NULL COMMENT '资产编号:资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '出厂编号:厂家印制的编号',
  `manufacturer` varchar(32) NULL COMMENT '生产厂家',
  `model_code` varchar(8) NULL COMMENT '型号:封印的生产型号',
  `purchase_date` date NULL COMMENT '购置日期:封印购入的时间',
  `eqip_prc` decimal(16,6) NULL COMMENT '设备单价:设备单价',
  `status_code` varchar(8) NULL COMMENT '状态:引用国家电网公司营销管理代码类集:5110.71电能表资产状态分类与代码',
  `box_bar_code` varchar(32) NULL COMMENT '箱条形码',
  `store_loc_id` bigint(20) NULL COMMENT '储位标识:储位编号',
  `remark` varchar(32) NULL COMMENT '备注:备注',
  `contract_id` bigint(20) NULL COMMENT '订货合同编号,用来与订货合同实体进行关联',
  `rcv_id` bigint(20) NULL COMMENT '到货标示',
  `bar_code` varchar(32) NULL COMMENT '条形码',
  `new_flag` varchar(8) NULL COMMENT '用于区分新表标志，01是、02否',
  `erp_batch_no` varchar(32) NULL COMMENT 'ERP提供的·物料号',
  `equip_code_id` bigint(20) NULL COMMENT '设备码',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_d_sim_ext` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `org_no` varchar(32) NULL COMMENT '管理单位',
  `rcv_no` varchar(32) NULL COMMENT '建档批号',
  `doc_create_no` varchar(32) NULL COMMENT '建档人',
  `apn` varchar(64) NOT NULL COMMENT 'APN接入点名称:引用标准代码simApn',
  `com_no` varchar(32) NULL COMMENT '串号',
  `billing_mode` varchar(8) NULL COMMENT '计费方式:引用标准代码simBilling',
  `use_type` varchar(8) NULL COMMENT '用途:引用标准代码simUse',
  `area_code` varchar(8) NULL COMMENT '行政区域:引用标准代码areaCode',
  `flow_no` varchar(32) NULL COMMENT '流水号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_d_wh` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `wh_no` varchar(16) NULL COMMENT '库房的用户自己编的外部编号',
  `name` varchar(256) NULL COMMENT '库房的名称',
  `belong_org` varchar(256) NULL COMMENT '库房所属机构的名称',
  `lab_level` varchar(8) NULL COMMENT '机构的级别。01：国家级、02：网省级、03：地市级、04：区县级、05：供电所',
  `type_code` varchar(8) NULL COMMENT '库房分类。01：混合库房、02：单一库房',
  `level_code` varchar(8) NULL COMMENT '库房级别。01：省级、02：一级、03：二级、04：三级',
  `operate_type_code` varchar(8) NULL COMMENT '运转方式。01：机器、02：人工',
  `factory_code` varchar(32) NULL COMMENT '自动化设备的制造单位',
  `t_size` int(11) NULL COMMENT '库房的总面积',
  `remark` varchar(256) NULL COMMENT '备注',
  `coverd_area` int(11) NULL COMMENT '库房的建筑面积',
  `cap_size` int(11) NULL COMMENT '库房的库容面积',
  `DEPT_NO` varchar(32) NULL COMMENT '所在部门',
  `status_code` varchar(8) NULL COMMENT '库房状态。01：运行、02：锁定、03：废弃',
  `person_resp_no` varchar(32) NULL COMMENT '管理库房的责任人的人员姓名',
  `wh_addr` varchar(256) NULL COMMENT '库房地址',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '管理单位',
  `covered_area` int(5) NULL COMMENT '建筑面积:库房的建筑面积',
  `wh_type` varchar(8) NULL COMMENT '库房类型 01自备库房 02中心库房 codeType=warehouseType',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_add_pl_prc` (
  `id` bigint(20) NOT NULL COMMENT '代征加收关系唯一标识，版本发生变化时，此标识变化',
  `det_id` bigint(20) NULL COMMENT '目录电度电价唯一标识，版本发生变化时，此标识变化',
  `pl_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.25 代收费用项目分类与代码',
  `pl_abbr` varchar(32) NULL COMMENT '代征项简称',
  `pl_name` varchar(256) NULL COMMENT '代征项名称',
  `pl_prc` double(12,8) NULL COMMENT '代征单价:代征单价，取自代征电价实体',
  `prc_io_flag` varchar(32) NULL COMMENT '价内代征：参与力率电费计算；价外代征：不参与力率电费计算；只统计不参与计算(如电铁还贷)',
  `disp_sn` int(11) NULL COMMENT '显示多个代征时，可根据习惯设定显示的顺序',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `pl_sort_code` varchar(4) NULL COMMENT '分类，0或者空是代征，1上网环节线损费，2 系统运行费，3其他，（2和3一起展示）',
  `time_flag` int(4) NULL COMMENT '分时标志',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_agent_items` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `para_vn` varchar(32) NOT NULL COMMENT '电价版本号，每次电价维护流程产生新版本号，该版本号直接取该流程的申请编号',
  `org_no` varchar(32) NOT NULL COMMENT '组织机构编码',
  `agent_code` varchar(32) NOT NULL COMMENT '该编码相对固定，编码规则：用电类别+电价分类+电压等级+倍数。',
  `agent_name` varchar(256) NOT NULL COMMENT '代理电价明细',
  `elec_type_code` varchar(8) NOT NULL COMMENT '引用国家电网公司营销管理代码类集5110.4  用电类别分类与代码，如：大工业用电、中小化肥、居民生活用电、农业生产用电、贫困县农业排灌用电、一般工商业',
  `agent_type` varchar(8) NOT NULL COMMENT '02单一制、01两部制',
  `volt_code` varchar(8) NOT NULL COMMENT '电价电压等级代码，引用国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表，重新进行编码，编码内容包括：220至380伏、1千伏至10千伏、35千伏至110千伏、110千伏至220千伏、220千伏到500千伏、500千伏至750千伏、750千伏及以上',
  `agent_prc` double(12,8) NOT NULL COMMENT '代理购电价',
  `agent_prc_ratio` double(12,8) NOT NULL COMMENT '惩罚系数',
  `agent_gain_prc` double(12,8) NOT NULL COMMENT '其中居民损益折合度',
  `agent_offset_prc` double(12,8) NOT NULL COMMENT '其中代理偏差折合度',
  `trans_dist_prc` double(12,8) NOT NULL COMMENT '输配电价',
  `cap_prc` double(12,8) NULL COMMENT '容量单价:容量单价',
  `dmd_prc` double(12,8) NULL COMMENT '需量单价:需量单价',
  `content1` varchar(312) NULL COMMENT '平均电价差额',
  `content2` varchar(168) NULL COMMENT '综合线损率',
  `content3` varchar(100) NULL COMMENT '上网环节线损费用度电折价',
  `content4` varchar(100) NULL COMMENT '系统运行费用度电折价',
  `content5` varchar(500) NULL COMMENT '代码内容5:代码的内容',
  `content6` varchar(312) NULL COMMENT '代码内容6:代码的内容，备用属性',
  `content7` varchar(168) NULL COMMENT '代码内容7:代码的内容',
  `content8` varchar(100) NULL COMMENT '代码内容8:代码的内容',
  `content9` varchar(100) NULL COMMENT '代码内容9:代码的内容',
  `content10` varchar(500) NULL COMMENT '代码内容10:代码的内容',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `remark` varchar(512) NULL COMMENT '备注信息',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_base_amt_arc` (
  `id` bigint(20) NOT NULL COMMENT '基本电费标识',
  `prc_amt_id` bigint(20) NULL COMMENT '用户电价电费标识',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `month_cap_pq` double(18,6) NULL COMMENT '月千伏安电量',
  `ba_type_code` varchar(8) NULL COMMENT '容量、需量',
  `sort_det` varchar(8) NULL COMMENT '根据业务需要基本电费可以继续细分，例如需量细分为：需量核定值基数内、超基数需量、需量加损等。业务上不要求细分的，此属性无效直接填写基本电费分类。',
  `ba_value` double(16,6) NULL COMMENT '基本电费计费量值:基本电费计费量值',
  `base_prc` double(12,8) NULL COMMENT '基本电价:基本电费的单价',
  `ba` double(18,2) NULL COMMENT '基本电费金额:基本电费金额，为基本电费结算值×基本电价',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `remark` varchar(255) NULL COMMENT '备注',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_base_prc` (
  `id` bigint(20) NOT NULL COMMENT '基本电价唯一标识，电价版本发生变化时，此标识变化',
  `cat_prc_id` bigint(20) NULL COMMENT '目录电价唯一标识，版本发生变化时，此标识变化',
  `prc_ti_code` varchar(8) NULL COMMENT '电价时段：如尖峰、峰、平、谷、脊谷',
  `cap_prc` double(12,8) NULL COMMENT '容量单价:容量单价',
  `dmd_prc` double(12,8) NULL COMMENT '需量单价:需量单价',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `ref_ts_flag` varchar(4) NULL COMMENT '基准时段标志，用于根据比例或浮动值维护其他时段时，基于此标识为“是”的进行维护',
  `range_type_code` varchar(8) NULL COMMENT '需量/容量指：41第一级、42第二级、43第三级，目录电价中按范围执行标志为否的，则此值为00',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_bill_para_ver` (
  `id` bigint(20) NOT NULL COMMENT '电价版本号，每次电价维护流程产生新版本号，该版本号直接取该流程的申请编号',
  `app_no` varchar(16) NULL COMMENT '流程实例的唯一标识,同时也可以作为版本号。',
  `par_ver_type` varchar(8) NULL COMMENT '1 电价、2 功率因数、3 变损标准',
  `par_bgn_date` datetime NULL COMMENT '某版本电费计算参数执行开始日期，此日开始有效',
  `par_end_date` datetime NULL COMMENT '某版本电费计算参数执行结束日期，此日仍然有效',
  `doc_no` varchar(50) NULL COMMENT '政策文件编号，使用汉字-数字组合，如：黔价格2015-494号',
  `doc_content` varchar(255) NULL COMMENT '政策文件内容',
  `brief` varchar(256) NULL COMMENT '版本简介',
  `release_flag` varchar(8) NULL COMMENT '标准参数是否已经发布，0未发布，1已发布',
  `doc_name` varchar(32) NULL COMMENT '文件名称',
  `release_date` datetime NULL COMMENT '标准参数发布日期',
  `doc_type` varchar(8) NULL COMMENT '版本类型',
  `org_no` varchar(32) NULL COMMENT '供电单位编号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_bill_rela_snap` (
  `id` bigint(20) NOT NULL COMMENT '计量点关系快照实体的内部唯一标识',
  `mp_para_snap_id` bigint(20) NULL COMMENT '计量点计费参数快照实体内部唯一标识',
  `mp_rela_id` bigint(20) NULL COMMENT '本实体记录的唯一标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `rela_sort_code` varchar(8) NULL COMMENT '此属性需要与相关计量点标识配合使用。其中描述主分、转供关系时，相关计量点标识为上级计量点的标识。描述转供关系时，相关的计量点属于不同的用电客户。如：0 主分、1 相加、2 相减、3 参考、4 楼梯照明分摊。',
  `rela_mp_id` bigint(20) NULL COMMENT '相关计量点标识',
  `rela_ratio` double(12,4) NULL COMMENT '关系比例值:根据计量点间的关系（如相加、相减）进行计算计量点的实际电量时，可指定相关计量点参与运算的比例',
  `direction_code` varchar(8) NULL COMMENT '根据计量点间的关系（如相加、相减）进行计算计量点的实际电量时，可指定相关计量点参与运算的计量方向，如正向、反向',
  `data_src` varchar(32) NULL COMMENT '标识数据来源是客户变更或者当前的客户档案',
  `rela_app_no` varchar(16) NULL COMMENT '产生快照时，描述该信息的数据产生来源，如果来源是客户变更，此指产生客户变更信息的流程申请编号，来源于当前的客户模型的，此编号可不填写',
  `chg_date` datetime NULL COMMENT '当数据来源是客户变更时的变更日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_bill_rela_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '计量点关系快照实体的内部唯一标识',
  `mp_para_snap_id` bigint(20) NULL COMMENT '计量点计费参数快照实体内部唯一标识',
  `mp_rela_id` bigint(20) NULL COMMENT '本实体记录的唯一标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `rela_sort_code` varchar(8) NULL COMMENT '此属性需要与相关计量点标识配合使用。其中描述主分、转供关系时，相关计量点标识为上级计量点的标识。描述转供关系时，相关的计量点属于不同的用电客户。如：0 主分、1 相加、2 相减、3 参考、4 楼梯照明分摊。',
  `rela_mp_id` bigint(20) NULL COMMENT '相关计量点标识',
  `rela_ratio` double(12,4) NULL COMMENT '关系比例值:根据计量点间的关系（如相加、相减）进行计算计量点的实际电量时，可指定相关计量点参与运算的比例',
  `direction_code` varchar(8) NULL COMMENT '根据计量点间的关系（如相加、相减）进行计算计量点的实际电量时，可指定相关计量点参与运算的计量方向，如正向、反向',
  `data_src` varchar(32) NULL COMMENT '标识数据来源是客户变更或者当前的客户档案',
  `rela_app_no` varchar(16) NULL COMMENT '产生快照时，描述该信息的数据产生来源，如果来源是客户变更，此指产生客户变更信息的流程申请编号，来源于当前的客户模型的，此编号可不填写',
  `chg_date` datetime NULL COMMENT '当数据来源是客户变更时的变更日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_calc_log` (
  `id` bigint(20) NOT NULL COMMENT '日志的唯一标识，采用序列方式编码',
  `calc_id` varchar(32) NULL COMMENT '标识为一笔电费',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `emp_no` varchar(32) NULL COMMENT '计算人员工号',
  `log_time` datetime NULL COMMENT '记录时间',
  `log_desc` varchar(4000) NULL COMMENT '日志内容描述',
  `log_type` varchar(8) NULL COMMENT '警告、差错',
  `create_time` timestamp NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_cat_prc` (
  `id` bigint(20) NOT NULL COMMENT '目录电价唯一标识，版本发生变化时，此标识变化',
  `para_vn` bigint(20) NULL,
  `prc_code` varchar(16) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.23 电度电价分类与代码，例如：10022001 大工业.10KV.电价',
  `org_no` varchar(1000) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位，用于目录电价实体，描述电价的执行单位',
  `prc_volt_code` varchar(8) NULL COMMENT '电价电压等级代码，
            引用国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表，重新进行编码，编码内容包括：220至380伏、1千伏至10千伏、35千伏至110千伏、110千伏至220千伏、220千伏到500千伏、500千伏至750千伏、750千伏及以上',
  `disc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.26 优惠方式分类与代码：国家淘汰目录电度电价增收、国家淘汰目录基本电价增收、国家淘汰电费比例增收',
  `cat_prc_abbr` varchar(256) NULL COMMENT '目录电价简称，例如“220/380V居民用电”简称为“居民照明”',
  `cat_prc_name` varchar(256) NULL COMMENT '目录电价名称',
  `range_flag` varchar(8) NULL COMMENT '是否按月份范围或电量范围执行。阶梯电价按电量范围，丰枯电价、采暖季节电价按月份范围执行',
  `ts_num` int(11) NULL COMMENT '目录电价的时段数目，如电价具有峰谷平时段，则时段数为3',
  `elec_type_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集5110.4  用电类别分类与代码，如：大工业用电、中小化肥、居民生活用电、农业生产用电、贫困县农业排灌用电、一般工商业',
  `pf_qty_flag` varchar(8) NULL COMMENT '该电价对应计费电量是否参与实际功率因数计算，其值为：是、否',
  `pfaa_flag` varchar(8) NULL COMMENT '该电价的目录电度电费是否参与计算功率因数电费，其值为：是、否',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `maint_mode_code` varchar(8) NULL COMMENT '1. 方式一：维护目录电度电价,2.方式二：维护浮动比例，除基准电价外都是浮动比例,3.方式三：维护浮动额度，除基准电价外都是浮动额度',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `reference_flag` int(11) NULL COMMENT '是否参照目录代征',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_cat_prc_det` (
  `id` bigint(20) NOT NULL COMMENT '目录电度电价唯一标识，版本发生变化时，此标识变化',
  `cat_prc_id` bigint(20) NULL COMMENT '目录电价唯一标识，版本发生变化时，此标识变化',
  `range_type_code` varchar(8) NULL COMMENT '对于丰枯指：丰水期、枯水期、平水期；对采暖（季节峰谷）指采暖期、非采暖期；阶梯电价指：第一级、第二级、第三级,目录电价中按范围执行标志为"否"的，则此值无效。',
  `cat_kwh_prc` double(12,8) NULL COMMENT '目录电度电价单价:目录电度电价指不含代征电价的电度电价，此属性描述其单价。',
  `kwh_prc` double(12,8) NULL COMMENT '电度电价单价:电度电价是指按用户用电度数计算的电价,此属性描述其单价。',
  `prc_ti_code` varchar(8) NULL COMMENT '电价时段：如尖峰、峰、平、谷、脊谷',
  `ref_ts_flag` varchar(8) NULL COMMENT '基准时段标志，用于根据比例或浮动值维护其他时段时，基于此标识为“是”的进行维护',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_cat_prc_det_items` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `para_vn` varchar(32) NOT NULL,
  `agent_items_id` bigint(20) NOT NULL COMMENT '代理购电省级电价表标识',
  `prc_id` bigint(20) NOT NULL COMMENT '电价唯一标识，版本发生变化时，此标识变化',
  `det_id` bigint(20) NOT NULL COMMENT '目录电度电价唯一标识，版本发生变化时，此标识变化',
  `agent_code` varchar(32) NOT NULL COMMENT '该编码相对固定，编码规则：用电类别+电价分类+电压等级+倍数。',
  `agent_name` varchar(32) NULL COMMENT '代理电价名称',
  `agent_prc` double(10,6) NOT NULL COMMENT '代理购电价',
  `agent_gain_prc` double(10,6) NULL COMMENT '其中居民损益折合度',
  `agent_offset_prc` double(10,6) NULL COMMENT '其中代理偏差折合度',
  `trans_dist_prc` double(10,6) NOT NULL COMMENT '输配电价',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `content1` varchar(312) NULL COMMENT '平均电价差额',
  `content2` varchar(168) NULL COMMENT '综合线损率',
  `content3` varchar(100) NULL COMMENT '上网环节线损费用度电折价',
  `content4` varchar(100) NULL COMMENT '系统运行费用度电折价',
  `content5` varchar(32) NULL COMMENT '扩展内容',
  `content6` varchar(32) NULL COMMENT '扩展内容',
  `content7` varchar(32) NULL COMMENT '扩展内容',
  `content8` varchar(32) NULL COMMENT '扩展内容',
  `content9` varchar(32) NULL COMMENT '扩展内容',
  `content10` varchar(32) NULL COMMENT '扩展内容',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_cons_prc_amt` (
  `id` bigint(20) NOT NULL COMMENT '用户电价电费标识',
  `prc_snap_id` bigint(20) NULL COMMENT '用户电价快照的唯一标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `amt_type` varchar(32) NULL COMMENT '市场化交易电费为1；市场化交易正偏差电费为2；传统营销电费为0；默认值为0。',
  `prc_code` varchar(16) NULL COMMENT '电价码',
  `para_vn` bigint(20) NULL,
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
                        引用国家电网公司营销管理代码类集:5110.4 用电类别
                        大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `trade_type_code` varchar(8) NULL COMMENT '行业类别，目前使用国民经济行业分类与代码 （GB/T 4754－2002）',
  `level_num` mediumint(5) NULL COMMENT '用于描述阶梯电价，非阶梯电价此值为1',
  `t_settle_pq` bigint(20) NULL COMMENT '该电价码该级数各时段结算电量合计值（不包含负偏差电量）',
  `t_amt` double(18,2) NULL COMMENT '若为市场化交易用户，为总结算电费:该电价码该级数各时段交易电费、输配和输配代征电费、偏差电费、力率电费、基本电费的合计值；否则，总结算电费:该电价码该级数各时段电度电费、力率电费、基本电费的合计值',
  `t_cat_kwh_amt` double(18,2) NULL COMMENT '该电价码该级数各时段目录电度电费合计值',
  `deal_pq` bigint(20) NULL COMMENT '竞价成交总电量。',
  `deal_amt` double(18,2) NULL COMMENT '总竞价交易电费',
  `lc_pq` bigint(20) NULL COMMENT '总长协电量',
  `lc_amt` double(18,2) NULL COMMENT '总长协电费',
  `t_trans_dist_pq` bigint(20) NULL COMMENT '用户电量有负偏差电量，总输配电量为用户实际用电量；否则为用户合同电量。',
  `t_trans_dist_amt` double(18,2) NULL COMMENT '输配电费',
  `t_posi_dev_pq` bigint(20) NULL COMMENT '用户正偏差电量
            用户正偏差电量，为用户实际用电量-合同电量。',
  `t_posi_dev_amt` double(18,2) NULL COMMENT '总正偏差电费',
  `t_negt_dev_pq` bigint(20) NULL COMMENT '总负偏差电量',
  `t_negt_dev_amt` double(18,2) NULL COMMENT '总负偏差电费',
  `t_posi_dev_check_pq` bigint(20) NULL COMMENT '总正偏差考核电量',
  `t_posi_dev_check_amt` double(18,2) NULL COMMENT '总正偏差考核电费',
  `t_negt_dev_check_pq` bigint(20) NULL COMMENT '总负偏差考核电量，随机存放到一个参与交易的目录电价下',
  `t_negt_dev_check_amt` double(18,2) NULL COMMENT '总负偏差考核电费',
  `t_pl_amt` double(18,2) NULL COMMENT '该电价码该级数各项代征电费合计值',
  `level_inc_pq` bigint(20) NULL COMMENT '执行阶梯电价的用户计算时,记录阶梯递增的电量',
  `app_code` varchar(32) NULL COMMENT '申请编号:申请编号，各业务流程的唯一标识。传统为计划申请编号，清算为清算计划申请编号',
  `t_ssu_pq` bigint(20) NULL COMMENT '自发自用电量，由内部消耗的电量',
  `t_ssu_pl_amt` double(18,2) NULL COMMENT '总自发自用代征电费，自发自用各项代征费用之和。',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `t_ol_ll_pq_amt` double(18,2) NULL COMMENT '上网环节线损电费',
  `t_sys_op_amt` double(18,2) NULL COMMENT '系统运行电费',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_cons_prc_amt_arc` (
  `id` bigint(20) NOT NULL COMMENT '用户电价电费标识',
  `app_code` varchar(32) NULL COMMENT '申请编号',
  `t_ssu_pq` bigint(20) NULL COMMENT '自发自用电量，由内部消耗的电量',
  `t_ssu_pl_amt` double(18,2) NULL COMMENT '总自发自用代征电费，自发自用各项代征费用之和。',
  `prc_snap_id` bigint(20) NULL COMMENT '用户电价快照的唯一标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_code` varchar(16) NULL COMMENT '电价码',
  `para_vn` bigint(20) NULL,
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `trade_type_code` varchar(8) NULL COMMENT '行业类别，目前使用国民经济行业分类与代码 （GB/T 4754－2002）',
  `level_num` int(11) NULL COMMENT '用于描述阶梯电价，非阶梯电价此值为1',
  `t_settle_pq` bigint(20) NULL COMMENT '总结算电量:该电价码该级数各时段结算电量合计值',
  `t_amt` double(18,2) NULL COMMENT '总结算电费:该电价码该级数各时段电度电费、力率电费、基本电费的合计值',
  `t_cat_kwh_amt` double(18,2) NULL COMMENT '总目录电度电费:该电价码该级数各时段目录电度电费合计值',
  `t_pl_amt` double(18,2) NULL COMMENT '总代征电费:该电价码该级数各项代征电费合计值',
  `level_inc_pq` bigint(20) NULL COMMENT '阶梯递增电量：执行阶梯电价的用户计算时,记录阶梯递增的电量',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `amt_type` varchar(32) NULL COMMENT '市场化交易电费为1；市场化交易正偏差电费为2；传统营销电费为0；默认值为0。',
  `deal_pq` bigint(20) NULL COMMENT '竞价成交总电量。',
  `deal_amt` double(18,2) NULL COMMENT '总交易电费',
  `lc_pq` bigint(20) NULL COMMENT '总长协电量',
  `lc_amt` double(18,2) NULL COMMENT '总长协电费',
  `t_trans_dist_pq` bigint(20) NULL COMMENT '用户电量有负偏差电量，总输配电量为用户实际用电量；否则为用户合同电量。',
  `t_trans_dist_amt` double(18,2) NULL COMMENT '总输配电费',
  `t_posi_dev_pq` bigint(20) NULL COMMENT '用户正偏差电量',
  `t_posi_dev_amt` double(18,2) NULL COMMENT '总正偏差电费',
  `t_negt_dev_pq` bigint(20) NULL COMMENT '总负偏差电量',
  `t_negt_dev_amt` double(18,2) NULL COMMENT '总负偏差电费',
  `t_posi_dev_check_pq` bigint(20) NULL COMMENT '总正偏差考核电量',
  `t_posi_dev_check_amt` double(18,2) NULL COMMENT '总正偏差考核电费',
  `t_negt_dev_check_pq` bigint(20) NULL COMMENT '总负偏差考核电量，随机存放到一个参与交易的目录电价下',
  `t_negt_dev_check_amt` double(18,2) NULL COMMENT '总负偏差考核电费',
  `t_ol_ll_pq_amt` double(18,2) NULL COMMENT '上网环节线损电费',
  `t_sys_op_amt` double(18,2) NULL COMMENT '系统运行电费',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_cons_snap` (
  `id` bigint(20) NOT NULL COMMENT '标识为一笔电费',
  `app_code` varchar(20) NULL,
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `cons_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `veri_rslt` varchar(32) NULL COMMENT '对电费计算结果的正确与否的判断结果，分为:正确、疑问、错误等',
  `veri_remark` varchar(256) NULL COMMENT '可以对某笔电费输入简短审核说明',
  `calc_date` datetime NULL COMMENT '电费计算的日期',
  `send_date` datetime NULL COMMENT '电费发行的日期',
  `cons_no` varchar(16) NULL COMMENT '用户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `cons_name` varchar(256) NULL COMMENT '用户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `cons_sort_code` varchar(8) NULL COMMENT '用户一种常用的分类方式，方便用户的管理
            01 高压，02 低压非居民，03 低压居民',
  `elec_addr` varchar(256) NULL COMMENT '用电客户的用电地址',
  `trade_type_code` varchar(8) NULL COMMENT '用电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `volt_code` varchar(8) NULL COMMENT '用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `hec_trade_code` varchar(8) NULL COMMENT '依据国家最新的高耗能行业划分',
  `create_date` datetime NULL COMMENT '电子用户档案的首次建立日期',
  `poweron_date` datetime NULL COMMENT '用户的首次送电日期',
  `cancel_date` datetime NULL COMMENT '销户业务信息归档的日期',
  `status_code` varchar(8) NULL COMMENT '用电客户的状态说明，说明客户是否处于业扩变更中或已销户
            引用国家电网公司营销管理代码类集:5110.9 客户状态标志代码
            正常用电客户，当前新装客户，当前变更客户，已销户客户',
  `busi_region_no` varchar(16) NULL COMMENT '营业户序号',
  `transfer_flag` varchar(8) NULL COMMENT '标识客户是否是转供相关客户，如果涉及转供，是属于转供户还是被转供户
            引用国家电网公司营销管理代码类集:5110.35 转供标志分类与代码
            无转供，转供户，被转供户',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `gp_code` varchar(8) NULL COMMENT '标识该笔电费是分次结算第几期，默认为正常的电费计算。
            0.电费计算 1.第一期 2.第二期 3.第三期',
  `calc_mark` varchar(255) NULL,
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `shift_no` varchar(16) NULL COMMENT '生产班次',
  `contract_cap` double(16,6) NULL COMMENT '合同容量:合同约定的本用户的容量',
  `run_cap` double(16,6) NULL COMMENT '运行容量',
  `market_user_no` varchar(40) NULL COMMENT '市场化客户编号',
  `company_no` varchar(32) NULL COMMENT '代理售电公司编号',
  `cons_market_type` varchar(8) NULL COMMENT '用户市场化类型(空或者00为传统用户，不参与市场化交易；01	批发用户
02	零售用户
0301	普通代购用户
0302	正当退市转代购用户
0303	无正当理由退市转代购用户
0304	有燃煤自发电代购用户
0305	高耗能代购用户。默认为空或者00)',
  `rural_cons_code` varchar(8) NULL COMMENT '用于区分是否为农网用电客户，对城乡类别进行分类编码，引用国家电网公司营销管理代码类集5110.104 处理现场分类与代码：01 城市   02 农村  03 特殊边远山区',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。在现场勘查环节录入该信息。后付费用户选择03，费控用户选择01或是04',
  `verify_date` datetime NULL COMMENT '电费审核日期',
  `busi_scale` varchar(8) NULL COMMENT '企业规模：busiScale 01空，02大型企业、03中型企业、04小微企业、05其他',
  `note_type_code` varchar(8) NULL COMMENT '用电客户每月电费默认打印的票据类型
            引用国家电网公司营销管理代码类集:5110.107票据类型
            普通发票，增值税发票，收据，无',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_cons_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '标识为一笔电费',
  `app_code` varchar(20) NULL,
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `cons_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `veri_rslt` varchar(32) NULL COMMENT '对电费计算结果的正确与否的判断结果，分为:正确、疑问、错误等',
  `veri_remark` varchar(256) NULL COMMENT '可以对某笔电费输入简短审核说明',
  `calc_date` datetime NULL COMMENT '电费计算的日期',
  `send_date` datetime NULL COMMENT '电费发行的日期',
  `cons_no` varchar(16) NULL COMMENT '用户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `cons_name` varchar(256) NULL COMMENT '用户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `cons_sort_code` varchar(8) NULL COMMENT '用户一种常用的分类方式，方便用户的管理
            01 高压，02 低压非居民，03 低压居民',
  `elec_addr` varchar(256) NULL COMMENT '用电客户的用电地址',
  `trade_type_code` varchar(8) NULL COMMENT '用电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `volt_code` varchar(8) NULL COMMENT '用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `hec_trade_code` varchar(8) NULL COMMENT '依据国家最新的高耗能行业划分',
  `create_date` datetime NULL COMMENT '电子用户档案的首次建立日期',
  `poweron_date` datetime NULL COMMENT '用户的首次送电日期',
  `cancel_date` datetime NULL COMMENT '销户业务信息归档的日期',
  `status_code` varchar(8) NULL COMMENT '用电客户的状态说明，说明客户是否处于业扩变更中或已销户
            引用国家电网公司营销管理代码类集:5110.9 客户状态标志代码
            正常用电客户，当前新装客户，当前变更客户，已销户客户',
  `busi_region_no` varchar(16) NULL COMMENT '营业户序号',
  `transfer_flag` varchar(8) NULL COMMENT '标识客户是否是转供相关客户，如果涉及转供，是属于转供户还是被转供户
            引用国家电网公司营销管理代码类集:5110.35 转供标志分类与代码
            无转供，转供户，被转供户',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `gp_code` varchar(8) NULL COMMENT '标识该笔电费是分次结算第几期，默认为正常的电费计算。
            0.电费计算 1.第一期 2.第二期 3.第三期',
  `calc_mark` varchar(255) NULL COMMENT '计算备注',
  `shift_no` varchar(16) NULL COMMENT '生产班次',
  `contract_cap` double NULL COMMENT '合同容量:合同约定的本用户的容量',
  `run_cap` double(16,6) NULL COMMENT '运行容量',
  `cons_market_type` varchar(8) NULL COMMENT '用户市场化类型(空或者00为传统用户，不参与市场化交易；01	批发用户
02	零售用户
0301	普通代购用户
0302	正当退市转代购用户
0303	无正当理由退市转代购用户
0304	有燃煤自发电代购用户
0305	高耗能代购用户。默认为空或者00)',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `market_user_no` varchar(40) NULL COMMENT '市场化客户编号',
  `company_no` varchar(32) NULL COMMENT '代理售电公司编号',
  `rural_cons_code` varchar(8) NULL COMMENT '城农网标志：用于区分是否为农网用电客户',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。在现场勘查环节录入该信息。后付费用户选择03，费控用户选择01或是04',
  `verify_date` datetime NULL COMMENT '电费审核日期',
  `busi_scale` varchar(8) NULL COMMENT '企业规模：busiScale 01空，02大型企业、03中型企业、04小微企业、05其他',
  `note_type_code` varchar(8) NULL COMMENT '用电客户每月电费默认打印的票据类型 引用国家电网公司营销管理代码类集:5110.107票据类型 普通发票，增值税发票，收据，无',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_consprc_snap` (
  `id` bigint(20) NOT NULL COMMENT '用户电价快照的唯一标识',
  `prc_tactic_snap_id` bigint(20) NULL COMMENT '用户定价策略快照的唯一标识',
  `prc_id` bigint(20) NULL COMMENT '用户电价的唯一标识，产生规则为流水号',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `sp_id` bigint(20) NULL COMMENT '受电点的唯一标识，产生规则为流水号',
  `pf_std_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.27 功率因数考核标准代码,
            0	不考核
            1	考核标准0.8
            2	考核标准0.85
            3	考核标准0.9',
  `pf_apq` bigint(20) NULL COMMENT '参与计算实际功率因数的有功电量,为一级计量点有功抄见电量+分摊损耗+参与实际功率因数计算的退补有功电量',
  `pf_rpq` bigint(20) NULL COMMENT '参与计算实际功率因数的无功电量,为一级计量点无功抄见电量+分摊损耗+参与实际功率因数计算的退补无功电量',
  `actual_pf` double(10,6) NULL COMMENT '实际功率因数:根据有功、无功电量计算出的实际功率因数,数值为0~1的数值，保留两位小数',
  `fix_pf` double(10,6) NULL COMMENT '固定力率:执行固定力率的用电客户的固定力率数值',
  `trade_type_code` varchar(8) NULL COMMENT '行业类别，目前使用国民经济行业分类与代码 （GB/T 4754－2002）',
  `prc_code` varchar(16) NULL COMMENT '电价码',
  `ts_flag` varchar(8) NULL COMMENT '是否执行峰谷标志：是、否，当此标志为否时，即使用户安装分时表，执行的电价也是分时电价，计费时仍按照基准时段的单价计费',
  `fe_flag` varchar(8) NULL COMMENT '是否执行丰、平、枯水期标志，1：是，0：否',
  `rela_app_no` varchar(16) NULL COMMENT '产生快照时，描述该信息的数据产生来源，如果来源是客户变更，此指产生客户变更信息的流程申请编号，来源于当前的客户模型的，此编号可不填写',
  `data_src` varchar(32) NULL COMMENT '标识数据来源是客户变更或者当前的客户档案',
  `chg_date` datetime NULL COMMENT '当数据来源是客户变更时的变更日期',
  `ps_org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类 引用国家电网公司营销管理代码类集:5110.4 用电类别 大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `reward_price` double(10,6) NULL COMMENT '奖励单价',
  `punish_price` double(10,6) NULL COMMENT '惩罚单价',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_consprc_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '用户电价快照的唯一标识',
  `prc_tactic_snap_id` bigint(20) NULL COMMENT '用户定价策略快照的唯一标识',
  `prc_id` bigint(20) NULL COMMENT '用户电价的唯一标识，产生规则为流水号',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `sp_id` bigint(20) NULL COMMENT '受电点的唯一标识，产生规则为流水号',
  `pf_std_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.27 功率因数考核标准代码,
            0  不考核
            1  考核标准0.8
            2  考核标准0.85
            3 考核标准0.9',
  `pf_apq` bigint(20) NULL COMMENT '参与计算实际功率因数的有功电量,为一级计量点有功抄见电量+分摊损耗+参与实际功率因数计算的退补有功电量',
  `pf_rpq` bigint(20) NULL COMMENT '参与计算实际功率因数的无功电量,为一级计量点无功抄见电量+分摊损耗+参与实际功率因数计算的退补无功电量',
  `actual_pf` double(10,6) NULL COMMENT '实际功率因数:根据有功、无功电量计算出的实际功率因数,数值为0~1的数值，保留两位小数',
  `fix_pf` double(10,6) NULL COMMENT '固定力率:执行固定力率的用电客户的固定力率数值',
  `trade_type_code` varchar(8) NULL COMMENT '行业类别，目前使用国民经济行业分类与代码 （GB/T 4754－2002）',
  `prc_code` varchar(16) NULL COMMENT '电价码',
  `ts_flag` varchar(8) NULL COMMENT '是否执行峰谷标志：是、否，当此标志为否时，即使用户安装分时表，执行的电价也是分时电价，计费时仍按照基准时段的单价计费',
  `fe_flag` varchar(8) NULL COMMENT '是否执行丰、平、枯水期标志，1：是，0：否',
  `rela_app_no` varchar(16) NULL COMMENT '产生快照时，描述该信息的数据产生来源，如果来源是客户变更，此指产生客户变更信息的流程申请编号，来源于当前的客户模型的，此编号可不填写',
  `data_src` varchar(32) NULL COMMENT '标识数据来源是客户变更或者当前的客户档案',
  `chg_date` datetime NULL COMMENT '当数据来源是客户变更时的变更日期',
  `ps_org_no` varchar(32) NULL COMMENT '供电单位的唯一编号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类 引用国家电网公司营销管理代码类集:5110.4 用电类别 大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `reward_price` double(10,6) NULL COMMENT '奖励单价',
  `punish_price` double(10,6) NULL COMMENT '惩罚单价',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_consprc_tactic_snap` (
  `id` bigint(20) NOT NULL COMMENT '用户定价策略快照的唯一标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `tactic_id` bigint(20) NULL COMMENT '用电客户定价策略的唯一标识',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `sp_id` bigint(20) NULL COMMENT '受电点的唯一标识，产生规则为流水号',
  `type_code` varchar(8) NULL COMMENT '描述用电客户受电点的定价策略：0 两部制，1 单一制',
  `ba_calc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.29 基本电费执行方式代码，包括：0 不计算、1 按容量、2 按需量、3 按容需对比、4容需并存',
  `dmd_spec_value` double(12,4) NULL COMMENT '需量核定值:按最大需量计算基本电费时，使用需量核定值属性，按容量计算基本电费或不计算基本电费时，不使用此属性',
  `pf_eval_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.28  功率因数考核方式代码，如
            0	不考核
            1	标准考核
            2	只奖不罚
            3	只罚不奖',
  `data_src` varchar(32) NULL COMMENT '标识数据来源是客户变更或者当前的客户档案',
  `rela_app_no` varchar(16) NULL COMMENT '产生快照时，描述该信息的数据产生来源，如果来源是客户变更，此指产生客户变更信息的流程申请编号，来源于当前的客户模型的，此编号可不填写',
  `chg_date` datetime NULL COMMENT '当数据来源是客户变更时的变更日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `run_status_code` varchar(8) NULL COMMENT '需量状态：01 运行、02  停用、03 拆除、04 暂停少量用电',
  `res_calc_mode` varchar(8) NULL COMMENT '系统备用费计算方式：01按用电变压器容量计算、02按发电机组容量计算、03按自发自用电量、04按发电量计算、05客户协议系统备用费固定额度、06不计算',
  `res_pro_fare` double(18,2) NULL COMMENT '协议额定值',
  `sp_cap` double(16,6) NULL COMMENT '受电点合同容量',
  `dmd_start_date` date NULL COMMENT '需量启用日期',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_consprc_tactic_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '用户定价策略快照的唯一标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `tactic_id` bigint(20) NULL COMMENT '用电客户定价策略的唯一标识',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `sp_id` bigint(20) NULL COMMENT '受电点的唯一标识，产生规则为流水号',
  `type_code` varchar(8) NULL COMMENT '描述用电客户受电点的定价策略：0 两部制，1 单一制',
  `ba_calc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.29 基本电费执行方式代码，包括：0 不计算、1 按容量、2 按需量、3 按容需对比、4容需并存',
  `dmd_spec_value` double(12,4) NULL COMMENT '需量核定值:按最大需量计算基本电费时，使用需量核定值属性，按容量计算基本电费或不计算基本电费时，不使用此属性',
  `pf_eval_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.28  功率因数考核方式代码，如
            0 不考核
            1  标准考核
            2 只奖不罚
            3 只罚不奖',
  `data_src` varchar(32) NULL COMMENT '标识数据来源是客户变更或者当前的客户档案',
  `rela_app_no` varchar(16) NULL COMMENT '产生快照时，描述该信息的数据产生来源，如果来源是客户变更，此指产生客户变更信息的流程申请编号，来源于当前的客户模型的，此编号可不填写',
  `chg_date` datetime NULL COMMENT '当数据来源是客户变更时的变更日期',
  `sp_cap` double(16,6) NULL COMMENT '受电点合同容量',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `run_status_code` varchar(8) NULL COMMENT '需量状态：01 运行、02  停用、03 拆除、04 暂停少量用电',
  `res_calc_mode` varchar(8) NULL COMMENT '系统备用费计算方式：01按用电变压器容量计算、02按发电机组容量计算、03按自发自用电量、04按发电量计算、05客户协议系统备用费固定额度、06不计算',
  `res_pro_fare` double(18,2) NULL COMMENT '协议额定值',
  `dmd_start_date` date NULL COMMENT '需量启用日期',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_cont_fee_arc` (
  `id` bigint(20) NOT NULL COMMENT '主键，序列生成',
  `app_no` varchar(32) NULL COMMENT '工单编号',
  `calc_id` bigint(20) NOT NULL COMMENT '电费计算标识',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `cons_no` varchar(16) NULL COMMENT '用户编号',
  `cont_type` varchar(8) NULL COMMENT '类型（01低保或02五保、03协议）',
  `ym` varchar(6) NULL COMMENT '电费年月',
  `t_settle_pq` bigint(20) NULL COMMENT '总电量',
  `t_amt` double(18,2) NULL COMMENT '总电费',
  `t_cat_kwh_amt` double(18,2) NULL COMMENT '目录电度电费',
  `exp_date` date NULL COMMENT '写入时间',
  `this_cont_pq` bigint(20) NULL COMMENT '本次优惠电量',
  `this_cont_amt` double(18,2) NULL COMMENT '本次优惠金额',
  `effect_flag` varchar(8) NULL COMMENT '生效标志',
  `effect_date` date NULL COMMENT '生效时间',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `trim_flag` int(11) NULL COMMENT '调整标志 未调整 0，已调整',
  `cont_pq` bigint(20) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_fc_mp_pq_det` (
  `id` bigint(20) NOT NULL COMMENT '计量点电量标识',
  `mp_para_snap_id` bigint(20) NULL COMMENT '计量点计费参数快照实体内部唯一标识',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `ap_pq_read` bigint(20) NULL COMMENT '计量点各时段有功抄见电量',
  `rpq_read` bigint(20) NULL COMMENT '计量点各时段无功抄见电量',
  `dmd_read` double(16,6) NULL COMMENT '抄见需量:计量点抄见需量示数×综合倍率的结果值',
  `read_pq_tsr` double(10,6) NULL COMMENT '抄见电量时段比例:计量点各时段有功抄见电量占计量点有功总电量的比值，为小于等于1的数值',
  `flaten_apq` bigint(20) NULL COMMENT '各时段调平后的抄见有功电量，单时段或各时段电量平衡的计量点此值等于抄见电量。例如当总抄见<>峰+平+谷，根据调平的规则，使调平后的总抄见=峰抄见+平抄见+谷抄见',
  `adj_read_tsr` double(10,6) NULL COMMENT '调平抄见时段比例:抄见电量各时段调平后，各时段占计量点总电量的比例',
  `remain_read_apq` bigint(20) NULL COMMENT '各时段有功抄见电量扣除分表有功电量后剩余的抄见电量',
  `remain_read_rpq` bigint(20) NULL COMMENT '各时段无功抄见电量扣除分表无功电量后剩余的抄见电量',
  `rp_read_tsr` double(10,6) NULL COMMENT '剩余抄见电量时段比例:计量点各时段剩余有功电量占计量点剩余总电量（计量点扣除转供和下级计量点的抄见电量）的比例，为小于等于1的数值',
  `ap_pq_deduct` bigint(20) NULL COMMENT '各时段扣除分表、转供计量点的有功电量',
  `rpq_deduct` bigint(20) NULL COMMENT '各时段扣除分表、转供计量点的无功电量',
  `ap_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铁损',
  `rp_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铁损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `ap_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铜损',
  `rp_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铜损',
  `ap_tl` bigint(20) NULL COMMENT '有功铁损+有功铜损',
  `rp_tl` bigint(20) NULL COMMENT '无功铁损+无功铜损',
  `ap_ll` bigint(20) NULL COMMENT '计量点各时段分摊的有功线损',
  `rp_ll` bigint(20) NULL COMMENT '计量点各时段分摊的无功线损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `pt_ap_loss` bigint(20) NULL COMMENT '对计量点加的pt有功损耗',
  `pt_rp_loss` bigint(20) NULL COMMENT '对计量点加的pt无功损耗',
  `spec_apq` bigint(20) NULL COMMENT '协议电量',
  `settle_apq` bigint(20) NULL COMMENT '计量点各时段有功计费电量，为剩余抄见电量与分摊的有功变线损电量之和',
  `settle_rpq` bigint(20) NULL COMMENT '计量点各时段无功计费电量，为剩余抄见电量与分摊的无功变线损电量之和',
  `check_rp` bigint(20) NULL COMMENT '无功考核电量',
  `up_pq` bigint(20) NULL COMMENT '上网电量',
  `rfspuh_share_pq` bigint(20) NULL COMMENT '拒购分摊电量',
  `actual_up_pq` bigint(20) NULL COMMENT '有效上网电量',
  `ssu_pq` bigint(20) NULL COMMENT '自用电量',
  `settle_apq_up` bigint(20) NULL COMMENT '结算上网电量 有效上网电量扣除自用部分',
  `dx_share_pq` bigint(20) NULL COMMENT '代销分摊电量',
  `wn_pq` bigint(20) NULL COMMENT '网内收购电量',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_fc_mp_pq_det_arc` (
  `id` bigint(20) NOT NULL COMMENT '计量点电量标识',
  `mp_para_snap_id` bigint(20) NULL COMMENT '计量点计费参数快照实体内部唯一标识',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `ap_pq_read` bigint(20) NULL COMMENT '计量点各时段有功抄见电量',
  `rpq_read` bigint(20) NULL COMMENT '计量点各时段无功抄见电量',
  `dmd_read` double(16,6) NULL COMMENT '抄见需量:计量点抄见需量示数×综合倍率的结果值',
  `read_pq_tsr` double(10,6) NULL COMMENT '抄见电量时段比例:计量点各时段有功抄见电量占计量点有功总电量的比值，为小于等于1的数值',
  `flaten_apq` bigint(20) NULL COMMENT '各时段调平后的抄见有功电量，单时段或各时段电量平衡的计量点此值等于抄见电量。例如当总抄见<>峰+平+谷，根据调平的规则，使调平后的总抄见=峰抄见+平抄见+谷抄见',
  `adj_read_tsr` double(10,6) NULL COMMENT '调平抄见时段比例:抄见电量各时段调平后，各时段占计量点总电量的比例',
  `remain_read_apq` bigint(20) NULL COMMENT '各时段有功抄见电量扣除分表有功电量后剩余的抄见电量',
  `remain_read_rpq` bigint(20) NULL COMMENT '各时段无功抄见电量扣除分表无功电量后剩余的抄见电量',
  `rp_read_tsr` double(10,6) NULL COMMENT '剩余抄见电量时段比例:计量点各时段剩余有功电量占计量点剩余总电量（计量点扣除转供和下级计量点的抄见电量）的比例，为小于等于1的数值',
  `ap_pq_deduct` bigint(20) NULL COMMENT '各时段扣除分表、转供计量点的有功电量',
  `rpq_deduct` bigint(20) NULL COMMENT '各时段扣除分表、转供计量点的无功电量',
  `ap_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铁损',
  `rp_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铁损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `ap_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铜损',
  `rp_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铜损',
  `ap_tl` bigint(20) NULL COMMENT '有功铁损+有功铜损',
  `rp_tl` bigint(20) NULL COMMENT '无功铁损+无功铜损',
  `ap_ll` bigint(20) NULL COMMENT '计量点各时段分摊的有功线损',
  `rp_ll` bigint(20) NULL COMMENT '计量点各时段分摊的无功线损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `pt_ap_loss` bigint(20) NULL COMMENT '对计量点加的pt有功损耗',
  `pt_rp_loss` bigint(20) NULL COMMENT '对计量点加的pt无功损耗',
  `spec_apq` bigint(20) NULL COMMENT '协议电量',
  `settle_apq` bigint(20) NULL COMMENT '计量点各时段有功计费电量，为剩余抄见电量与分摊的有功变线损电量之和',
  `settle_rpq` bigint(20) NULL COMMENT '计量点各时段无功计费电量，为剩余抄见电量与分摊的无功变线损电量之和',
  `check_rp` bigint(20) NULL COMMENT '无功考核电量',
  `up_pq` bigint(20) NULL COMMENT '上网电量',
  `rfspuh_share_pq` bigint(20) NULL COMMENT '拒购分摊电量',
  `actual_up_pq` bigint(20) NULL COMMENT '有效上网电量',
  `ssu_pq` bigint(20) NULL COMMENT '自用电量',
  `settle_apq_up` bigint(20) NULL COMMENT '结算上网电量 有效上网电量扣除自用部分',
  `dx_share_pq` bigint(20) NULL COMMENT '代销分摊电量',
  `wn_pq` bigint(20) NULL COMMENT '网内收购电量',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_gc_accu_pq` (
  `id` bigint(20) NOT NULL COMMENT '主键标识',
  `app_no` varchar(32) NULL COMMENT '关联编号',
  `calc_id` bigint(20) NULL COMMENT '计算标识',
  `gc_no` varchar(16) NULL COMMENT '发电用户编号',
  `gc_name` varchar(256) NULL COMMENT '发电用户名称',
  `org_no` varchar(16) NULL COMMENT '组织机构单位',
  `pay_ym` varchar(8) NULL COMMENT '应付年月',
  `contact_cap` double(18,2) NULL COMMENT '项目容量',
  `gc_pq` bigint(20) NULL COMMENT '发电量',
  `total_gc_pq` bigint(20) NULL COMMENT '累计发电量',
  `year_gc_pq` bigint(20) NULL COMMENT '年累计发电量',
  `used_hour` double(18,2) NULL COMMENT '当月的利用小时数',
  `year_used_hour` double(18,2) NULL COMMENT '年累计利用小时数',
  `total_used_hour` double(18,2) NULL COMMENT '累计利用小时数',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_gc_accu_pq_arc` (
  `id` bigint(20) NOT NULL COMMENT '主键标识',
  `app_no` varchar(32) NULL COMMENT '关联编号',
  `calc_id` bigint(20) NULL COMMENT '计算标识',
  `gc_no` varchar(16) NULL COMMENT '发电用户编号',
  `gc_name` varchar(256) NULL COMMENT '发电用户名称',
  `org_no` varchar(16) NULL COMMENT '组织机构单位',
  `pay_ym` varchar(8) NULL COMMENT '应付年月',
  `contact_cap` double(18,2) NULL COMMENT '项目容量',
  `gc_pq` bigint(20) NULL COMMENT '发电量',
  `total_gc_pq` bigint(20) NULL COMMENT '累计发电量',
  `year_gc_pq` bigint(20) NULL COMMENT '年累计发电量',
  `used_hour` double(18,2) NULL COMMENT '当月的利用小时数',
  `year_used_hour` double(18,2) NULL COMMENT '年累计利用小时数',
  `total_used_hour` double(18,2) NULL COMMENT '累计利用小时数',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_gc_snap` (
  `id` bigint(20) NOT NULL COMMENT '标识为一笔电费',
  `app_code` varchar(16) NOT NULL COMMENT '申请编号，各业务流程的唯一标识。',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `gc_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `org_no` varchar(32) NULL COMMENT '一般是发电客户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `veri_rslt` varchar(32) NULL COMMENT '对电费计算结果的正确与否的判断结果，分为:正确、疑问、错误等',
  `veri_remark` varchar(256) NULL COMMENT '可以对某笔电费输入简短审核说明',
  `calc_date` datetime NULL COMMENT '电费计算的日期',
  `send_date` datetime NULL COMMENT '电费发行的日期',
  `gc_no` varchar(16) NULL COMMENT '发电客户的外部标识
                        引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `gc_name` varchar(256) NULL COMMENT '发电客户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `gc_sort_code` varchar(8) NULL COMMENT '发电客户一种常用的分类方式，方便发电客户的管理
            引用国家电网公司营销管理代码类集
            01 高压，02 低压',
  `gc_addr` varchar(256) NULL COMMENT '用电客户的用电地址',
  `trade_type_code` varchar(8) NULL COMMENT '发电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `volt_code` varchar(8) NULL COMMENT '发电客户的并网电压等级代码，多个并网点时取并网点电压等级最高的并网电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `build_date` datetime NULL COMMENT '电子用户档案的首次建立日期',
  `gc_date` datetime NULL COMMENT '发电客户的首次并网日期',
  `cancel_date` datetime NULL COMMENT '销户业务信息归档的日期',
  `status_code` varchar(8) NULL COMMENT '发电客户的状态说明，说明客户是否处于发电业务中或已销户
            引用国家电网公司营销管理代码类集
            0 正常发电客户 1 当前新装客户 2 当前变更客户 9 已销户客户',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `gp_code` varchar(8) NULL COMMENT '标识该笔电费是分次结算第几期，默认为正常的电费计算。
                        0.电费计算 1.第一期 2.第二期 3.第三期',
  `gc_type_code` varchar(8) NULL COMMENT '发电客户的发电方式编码
引用国家电网公司营销管理代码类集
01 水力  02 火力 03 风力 04 光伏',
  `abso_mode` varchar(8) NULL COMMENT '发电客户发电量的消纳方式
            引用国家电网公司营销管理代码类集
            01 全部自用 02 全部上网  03自发自用余电上网',
  `tax_rate` double(10,6) NULL COMMENT '税率代码与票据类型代码相对应
            ：
            01 0.03 
            02 0.06 
            03 0.17 
            04 0.00',
  `cen_gov_sub` varchar(8) NULL COMMENT '中央财政补助模式：
            01 金太阳
            02 金屋顶
            03 度电补助
            04 光电建筑一体化',
  `pro_gra` varchar(8) NULL COMMENT '省级是否补助：
            01 是
            02 否',
  `city_gra` varchar(8) NULL COMMENT '市级是否补助：
            01 是
            02 否',
  `county_gra` varchar(8) NULL COMMENT '县级是否补助：
            01 是
            02 否',
  `resource_area` varchar(4) NULL COMMENT '资源区',
  `switch_type` varchar(8) NULL COMMENT '接入方式
01 用户侧 02公共电网',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `verify_date` datetime NULL COMMENT '电费审核日期',
  `contract_cap` double(16,6) NULL COMMENT '合同约定的本发电用户的装机容量',
  `fc_cust_type` varchar(2) NULL COMMENT '发电客户分类:
2 分布式能源；
3电厂发电
默认为2',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_gc_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '标识为一笔电费',
  `app_code` varchar(16) NOT NULL COMMENT '申请编号，各业务流程的唯一标识。',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `gc_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `org_no` varchar(32) NOT NULL COMMENT '一般是发电客户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `veri_rslt` varchar(32) NULL COMMENT '对电费计算结果的正确与否的判断结果，分为:正确、疑问、错误等',
  `veri_remark` varchar(256) NULL COMMENT '可以对某笔电费输入简短审核说明',
  `calc_date` datetime NULL COMMENT '电费计算的日期',
  `send_date` datetime NULL COMMENT '电费发行的日期',
  `gc_no` varchar(16) NULL COMMENT '发电客户的外部标识
                        引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `gc_name` varchar(256) NULL COMMENT '发电客户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `gc_sort_code` varchar(8) NULL COMMENT '发电客户一种常用的分类方式，方便发电客户的管理
            引用国家电网公司营销管理代码类集
            01 高压，02 低压',
  `gc_addr` varchar(256) NULL COMMENT '用电客户的用电地址',
  `trade_type_code` varchar(8) NULL COMMENT '发电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `volt_code` varchar(8) NULL COMMENT '发电客户的并网电压等级代码，多个并网点时取并网点电压等级最高的并网电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `build_date` datetime NULL COMMENT '电子用户档案的首次建立日期',
  `gc_date` datetime NULL COMMENT '发电客户的首次并网日期',
  `cancel_date` datetime NULL COMMENT '销户业务信息归档的日期',
  `status_code` varchar(8) NULL COMMENT '发电客户的状态说明，说明客户是否处于发电业务中或已销户
            引用国家电网公司营销管理代码类集
            0 正常发电客户 1 当前新装客户 2 当前变更客户 9 已销户客户',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `gp_code` varchar(8) NULL COMMENT '标识该笔电费是分次结算第几期，默认为正常的电费计算。
                        0.电费计算 1.第一期 2.第二期 3.第三期',
  `gc_type_code` varchar(8) NULL COMMENT '发电客户的发电方式编码
引用国家电网公司营销管理代码类集
01 水力  02 火力 03 风力 04 光伏',
  `abso_mode` varchar(8) NULL COMMENT '发电客户发电量的消纳方式
            引用国家电网公司营销管理代码类集
            01 全部自用 02 全部上网  03自发自用余电上网',
  `tax_rate` double(10,6) NULL COMMENT '税率代码与票据类型代码相对应
            ：
            01 0.03 
            02 0.06 
            03 0.17 
            04 0.00',
  `cen_gov_sub` varchar(8) NULL COMMENT '中央财政补助模式：
            01 金太阳
            02 金屋顶
            03 度电补助
            04 光电建筑一体化',
  `pro_gra` varchar(8) NULL COMMENT '省级是否补助：
            01 是
            02 否',
  `city_gra` varchar(8) NULL COMMENT '市级是否补助：
            01 是
            02 否',
  `county_gra` varchar(8) NULL COMMENT '县级是否补助：
            01 是
            02 否',
  `resource_area` varchar(4) NULL COMMENT '资源区',
  `switch_type` varchar(8) NULL COMMENT '接入方式
01 用户侧 02公共电网',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `verify_date` datetime NULL COMMENT '电费审核日期',
  `contract_cap` double(16,6) NULL COMMENT '合同约定的本发电用户的装机容量',
  `fc_cust_type` varchar(2) NULL COMMENT '发电客户分类:
2 分布式能源；
3电厂发电
默认为2',
  PRIMARY KEY (`id`, `ym`, `org_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_geg_gc_rela_snap` (
  `id` bigint(20) NOT NULL COMMENT '关联集团与发电客户实体的快照标识',
  `app_no` varchar(32) NULL COMMENT '工单编号',
  `calc_id` bigint(20) NULL COMMENT '计算标识',
  `geg_id` bigint(20) NULL COMMENT '集团标识',
  `geg_no` varchar(32) NULL COMMENT '集团编号',
  `geg_name` varchar(64) NULL COMMENT '集团名称',
  `gc_id` bigint(20) NULL COMMENT '发电用户（电厂）标识',
  `org_no` varchar(32) NULL COMMENT '组织单位',
  `ym` varchar(8) NULL COMMENT '电费年月',
  `gw_prc` double(12,8) NULL COMMENT '过网单价',
  `as_share_flag` int(11) NULL COMMENT '参与代销分摊标识',
  `as_share_order` int(11) NULL COMMENT '参与代销分摊顺序',
  `rfspuh_share_flag` int(11) NULL COMMENT '参与拒购分摊标识',
  `rfspuh_share_order` int(11) NULL COMMENT '参与拒购分摊顺序',
  `ddtgw_pq_flag` int(11) NULL COMMENT '参与抵扣过网标识',
  `ddtgw_pq_order` int(11) NULL COMMENT '参与抵扣过网顺序',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_geg_gc_rela_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '关联集团与发电客户实体的快照标识',
  `app_no` varchar(32) NULL COMMENT '工单编号',
  `calc_id` bigint(20) NULL COMMENT '计算标识',
  `geg_id` bigint(20) NULL COMMENT '集团标识',
  `geg_no` varchar(32) NULL COMMENT '集团编号',
  `geg_name` varchar(64) NULL COMMENT '集团名称',
  `gc_id` bigint(20) NULL COMMENT '发电用户（电厂）标识',
  `gc_no` varchar(16) NULL COMMENT '发电编号',
  `org_no` varchar(32) NULL COMMENT '组织单位',
  `ym` varchar(8) NULL COMMENT '电费年月',
  `gw_prc` double(12,8) NULL COMMENT '过网单价',
  `as_share_flag` int(11) NULL COMMENT '参与代销分摊标识',
  `as_share_order` int(11) NULL COMMENT '参与代销分摊顺序',
  `rfspuh_share_flag` int(11) NULL COMMENT '参与拒购分摊标识',
  `rfspuh_share_order` int(11) NULL COMMENT '参与拒购分摊顺序',
  `ddtgw_pq_flag` int(11) NULL COMMENT '参与抵扣过网标识',
  `ddtgw_pq_order` int(11) NULL COMMENT '参与抵扣过网顺序',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_kwh_amt` (
  `id` bigint(20) NOT NULL COMMENT '电度电费标识',
  `prc_amt_id` bigint(20) NULL COMMENT '用户电价电费标识',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `settle_apq` bigint(20) NULL COMMENT '有功结算电量:计量点各时段有功计费电量，为剩余抄见电量与分摊的有功变线损电量之和',
  `cat_kwh_prc` double(12,8) NULL COMMENT '目录电度电价单价:目录电度电价单价',
  `cat_kwh_amt` double(18,2) NULL COMMENT '目录电度电费金额:目录电度电费金额',
  `kwh_prc` double(12,8) NULL COMMENT '电度电价单价:电度电价单价',
  `kwh_amt` double(18,2) NULL COMMENT '电度电费金额:电度电费金额',
  `flat_bal` double(20,6) NULL COMMENT '调平差额:计费结果中电度电费与目录电度电费+各项代征的差值，此值做为中间结果，根据需要决定是否需要存储，不存储的此值为0',
  `level_inc_pq` bigint(20) NULL COMMENT '阶梯递增电量：执行阶梯电价的用户计算时,记录阶梯递增的电量',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `pq_type_code` varchar(8) NULL COMMENT '电费类型',
  `contract_Id` bigint(20) NULL COMMENT '合同标识',
  `trans_dist_pq` bigint(20) NULL COMMENT '输配电费电量',
  `trans_dist_amt_prc` double(12,8) NULL COMMENT '输配单价',
  `trans_dist_amt` double(18,2) NULL COMMENT '输配电费',
  `deal_pq` bigint(20) NULL COMMENT '交易电量',
  `deal_prc` double(12,8) NULL COMMENT '交易单价',
  `deal_amt` double(18,2) NULL COMMENT '交易电费',
  `posi_dev_check_pq` bigint(20) NULL COMMENT '超用考核电量',
  `posi_dev_check_prc` double(12,8) NULL COMMENT '超用考核单价',
  `posi_dev_check_amt` double(18,2) NULL COMMENT '超用考核电费',
  `negt_dev_check_pq` bigint(20) NULL COMMENT '负偏差考核电量',
  `negt_dev_check_prc` double(12,8) NULL COMMENT '负偏差考核单价',
  `negt_dev_check_amt` double(18,2) NULL COMMENT '负偏差考核电费',
  `ol_ll_pq_prc` double(12,8) NULL COMMENT '上网环节线损单价',
  `ol_ll_pq_amt` double(18,2) NULL COMMENT '上网环节线损电费',
  `sys_op_prc` double(12,8) NULL COMMENT '系统运行费用单价',
  `sys_op_amt` double(18,2) NULL COMMENT '系统运行电费',
  `market_prc` double(12,8) NULL COMMENT '纯市场化单价',
  `market_amt` double(18,2) NULL COMMENT '纯市场化费用',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_kwh_amt_arc` (
  `id` bigint(20) NOT NULL COMMENT '电度电费标识',
  `prc_amt_id` bigint(20) NULL COMMENT '用户电价电费标识',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `settle_apq` bigint(20) NULL COMMENT '有功结算电量:计量点各时段有功计费电量，为剩余抄见电量与分摊的有功变线损电量之和',
  `cat_kwh_prc` double(12,8) NULL COMMENT '目录电度电价单价:目录电度电价单价',
  `cat_kwh_amt` double(18,2) NULL COMMENT '目录电度电费金额:目录电度电费金额',
  `kwh_prc` double(12,8) NULL COMMENT '电度电价单价:电度电价单价',
  `kwh_amt` double(18,2) NULL COMMENT '电度电费金额:电度电费金额',
  `flat_bal` double(10,6) NULL COMMENT '调平差额:计费结果中电度电费与目录电度电费+各项代征的差值，此值做为中间结果，根据需要决定是否需要存储，不存储的此值为0',
  `level_inc_pq` bigint(20) NULL COMMENT '阶梯递增电量：执行阶梯电价的用户计算时,记录阶梯递增的电量',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `pq_type_code` varchar(8) NULL COMMENT '电费类型',
  `contract_Id` bigint(20) NULL COMMENT '合同标识',
  `trans_dist_pq` bigint(20) NULL COMMENT '输配电费电量',
  `trans_dist_amt_prc` double(12,8) NULL COMMENT '输配单价',
  `trans_dist_amt` double(18,2) NULL COMMENT '输配电费',
  `deal_pq` bigint(20) NULL COMMENT '交易电量',
  `deal_prc` double(12,8) NULL COMMENT '交易单价',
  `deal_amt` double(18,2) NULL COMMENT '交易电费',
  `posi_dev_check_pq` bigint(20) NULL COMMENT '超用考核电量',
  `posi_dev_check_prc` double(12,8) NULL COMMENT '超用考核单价',
  `posi_dev_check_amt` double(18,2) NULL COMMENT '超用考核电费',
  `negt_dev_check_pq` bigint(20) NULL COMMENT '负偏差考核电量',
  `negt_dev_check_prc` double(12,8) NULL COMMENT '负偏差考核单价',
  `negt_dev_check_amt` double(18,2) NULL COMMENT '负偏差考核电费',
  `ol_ll_pq_prc` double(12,8) NULL COMMENT '上网环节线损单价',
  `ol_ll_pq_amt` double(18,2) NULL COMMENT '上网环节线损电费',
  `sys_op_prc` double(12,8) NULL COMMENT '系统运行费用单价',
  `sys_op_amt` double(18,2) NULL COMMENT '系统运行电费',
  `market_prc` double(12,8) NULL COMMENT '纯市场化单价',
  `market_amt` double(18,2) NULL COMMENT '纯市场化费用',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_line_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '线路快照ID',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `line_code` varchar(16) NULL COMMENT '线路的编码',
  `line_name` varchar(256) NULL COMMENT '线路名称',
  `line_org_no` varchar(32) NULL COMMENT '线路管理单位',
  `volt_code` varchar(8) NULL COMMENT '线路电压',
  `line_len` double(12,4) NULL COMMENT '导线长度:导线长度,单位米',
  `chg_date` datetime NULL COMMENT '线路最后的变更时间',
  `ln_flag` varchar(8) NULL COMMENT '有损无损标志',
  `line_run_status` varchar(8) NULL COMMENT '标识线路当前是运行、停用、拆除。',
  `ll_calc_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.34 线损计算方式分类与代码
            0 不计算
            1 按定比
            2 按定量
            3 按标准公式
            4 按标准查表',
  `ap_ll_value` double(12,4) NULL COMMENT '有功线损计算值:当计量点按定量或定比计算有功线损时，使用此属性。有功线损计算方式为定量时，则此值需为大于1的整数，为定比时此值为大于0小于1的小数，其他有功线损计算方式此值无效，统一填写0',
  `rp_ll_value` double(12,4) NULL COMMENT '无功线损计算值:当计量点按定量或定比计算无功线损时，使用此属性。按定量计算则此值需为大于1的整数，按定比值时此值为大于0小于1的小数',
  `resi_unitlen` double(12,4) NULL COMMENT '单位长度线路电阻:单位长度线路电阻，按照公式计算线损用',
  `reac_unitlen` double(12,4) NULL COMMENT '单位长度线路电抗:单位长度线路电阻，按照公式计算线损用',
  `t_apq` bigint(20) NULL COMMENT '有功总抄见电量+总有功变损+参与计算变线损计算的退补有功电量之和',
  `t_rpq` bigint(20) NULL COMMENT '无功总抄见电量+总无功变损+参与计算变线损计算的退补无功电量之和',
  `gateway_pq` bigint(20) NULL COMMENT '用于按照关口表扣减方式计算线损使用的关口电量',
  `ap_ll` bigint(20) NULL COMMENT '计量点各时段分摊的有功线损',
  `rp_ll` bigint(20) NULL COMMENT '计量点各时段分摊的无功线损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_mp_para_snap` (
  `id` bigint(20) NOT NULL COMMENT '计量点计费参数快照实体内部唯一标识',
  `prc_tactic_snap_id` bigint(20) NULL COMMENT '用户定价策略快照的唯一标识',
  `mp_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `prc_id` bigint(20) NULL COMMENT '用户电价的唯一标识，产生规则为流水号',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `meas_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.33电能计量方式代码（1高供高计、2高供低计、3低供低计）',
  `sp_id` bigint(20) NULL COMMENT '受电点的唯一标识，产生规则为流水号',
  `pq_calc_mode` varchar(8) NULL COMMENT '计量点不具备装备条件，则计费时确定为是定量或者定比或按日协定
             引用国家电网公司营销管理代码类集:5110..21 电量计算方式代码，其值通常为实抄（装表计量）、定比、 定量、按日协定',
  `mp_level_num` int(11) NULL COMMENT '用于描述计量点在客户计费计量点间的所处联接层次，客户的顶级计量点则计量点级数为1，次级计量点（业务上称为分表或子表）级数为2，依次类推',
  `fqr_value` double(14,6) NULL COMMENT '定量定比值:定量定比值，与电量计算方式代码配合使用：计量点类型为定量、或按日协定时，此值为大于1的整数，计量点类型为定比时，此值为大于0的小于1的小数，计量点类型为实表时，此值无效，统一为0',
  `fr_deduct_flag` varchar(8) NULL COMMENT '当定比比例定在主表和分表的电量差值时，定比抄见电量是定比值乘以主表和分表的电量差值，定比扣减标志用于描述计算该差值时是否需要扣除此计量点的抄见电量。其值为：是、否',
  `deduct_order` int(11) NULL COMMENT '需求中下列情况不需要使用此属性值：
            主表下存在多个同级分表，主表扣减分表电量的扣减顺序为：
            1)	首先扣减被转供户的电量
            2)	其次扣减实抄分表电量
            3)	再次扣减定比定量电量
            此属性用于描述多个相同计量点类型的计量点运算顺序，例如多个定量值，则应指定定量间的顺序，计算主表的实际电量根据顺序扣除分计量点的电量。',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `equip_group_no` varchar(32) NULL COMMENT '设备的组号,在计量点上主要用于计算变损时，描述该计量点属于哪个变组。',
  `tl_share_flag` varchar(8) NULL COMMENT '计量点是否分摊变压器损耗，当为否时，计量点不参与变损电量分摊.其值为：是、否',
  `ll_share_flag` varchar(8) NULL COMMENT '计量点是否分摊线损，当为否时，计量点不参与专线线损电量分摊。其值为：是、否',
  `tl_bill_flag` varchar(8) NULL COMMENT '计量点分摊的变损是否计费，当计量点参与变损分摊但不计费时，实际是供电企业承担了这些计量点的分摊变损。其值为：是、否',
  `ll_bill_flag` varchar(8) NULL COMMENT '计量点分摊的线损是否计费，当计量点参与线损分摊但不计费时，实际是供电企业承担了这些计量点的分摊线损。其值为：是、否',
  `ll_calc_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.34 线损计算方式分类与代码
            与有功线损计算值配合使用,用于计量点，其值为：
            1	按定比
            2	按定量',
  `ap_ll_value` double(12,4) NULL COMMENT '有功线损计算值:当计量点按定量或定比计算有功线损时，使用此属性。有功线损计算方式为定量时，则此值需为大于1的整数，为定比时此值为大于0小于1的小数，其他有功线损计算方式此值无效，统一填写0',
  `rp_ll_value` double(12,4) NULL COMMENT '无功线损计算值:当计量点按定量或定比计算无功线损时，使用此属性。按定量计算则此值需为大于1的整数，按定比值时此值为大于0小于1的小数',
  `mp_cap` double(16,6) NULL COMMENT '计量点容量:客户计量点的用电容量，通常用于客户总用电量为零时，则按照此容量值占应分摊计量点容量的比例进行分摊变损线损损耗',
  `ll_share_value` double(12,4) NULL COMMENT '线损分摊协议值:用于根据用户自定协议分摊线损，当多个计量点分摊线损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的线损为总线损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `tl_share_value` double(12,4) NULL COMMENT '变损分摊协议值:用于根据用户自定协议分摊变损，当多个计量点分摊变损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的变损为总变损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `pt_ap_loss` bigint(20) NULL COMMENT '对计量点加的pt有功损耗',
  `pt_rp_loss` bigint(20) NULL COMMENT '对计量点加的pt无功损耗',
  `mp_ap_t_pq` bigint(20) NULL COMMENT '计量点的合计有功售电量，为计量点电量的有功计费电量汇总值，含分摊的各无功损耗,主要用于统计线路、台区的无功电量',
  `t_rpq` bigint(20) NULL COMMENT '计量点的合计无功电量，为计量点电量的有功电量汇总值，含分摊的各有功损耗,主要用于统计线路、台区的无功电量',
  `data_src` varchar(32) NULL COMMENT '标识数据来源是客户变更或者当前的客户档案',
  `rela_app_no` varchar(16) NULL COMMENT '产生快照时，描述该信息的数据产生来源，如果来源是客户变更，此指产生客户变更信息的流程申请编号，来源于当前的客户模型的，此编号可不填写',
  `chg_date` datetime NULL COMMENT '当数据来源是客户变更时的变更日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `run_date` date NULL COMMENT '计量点投运日期',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `app_code` varchar(20) NULL,
  `usage_type_code` varchar(8) NULL COMMENT '计量点用途',
  `deal_flag` int(11) NULL COMMENT '是否市场化：1参与市场化交易；0不参与市场化交易。默认为0不参与',
  `trans_dist_prc_code` varchar(32) NULL COMMENT '输配电价码',
  `ts_flag` int(11) NULL COMMENT '峰谷标志：输配电价是否执行峰谷',
  `settlement_type` varchar(36) NULL COMMENT '交易品种',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_mp_para_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '计量点计费参数快照实体内部唯一标识',
  `prc_tactic_snap_id` bigint(20) NULL COMMENT '用户定价策略快照的唯一标识',
  `mp_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `prc_id` bigint(20) NULL COMMENT '用户电价的唯一标识，产生规则为流水号',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `meas_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.33电能计量方式代码（1高供高计、2高供低计、3低供低计）',
  `sp_id` bigint(20) NULL COMMENT '受电点的唯一标识，产生规则为流水号',
  `pq_calc_mode` varchar(8) NULL COMMENT '计量点不具备装备条件，则计费时确定为是定量或者定比或按日协定
             引用国家电网公司营销管理代码类集:5110..21 电量计算方式代码，其值通常为实抄（装表计量）、定比、 定量、按日协定',
  `mp_level_num` int(11) NULL COMMENT '用于描述计量点在客户计费计量点间的所处联接层次，客户的顶级计量点则计量点级数为1，次级计量点（业务上称为分表或子表）级数为2，依次类推',
  `fqr_value` double(12,4) NULL COMMENT '定量定比值:定量定比值，与电量计算方式代码配合使用：计量点类型为定量、或按日协定时，此值为大于1的整数，计量点类型为定比时，此值为大于0的小于1的小数，计量点类型为实表时，此值无效，统一为0',
  `fr_deduct_flag` varchar(8) NULL COMMENT '当定比比例定在主表和分表的电量差值时，定比抄见电量是定比值乘以主表和分表的电量差值，定比扣减标志用于描述计算该差值时是否需要扣除此计量点的抄见电量。其值为：是、否',
  `deduct_order` int(11) NULL COMMENT '需求中下列情况不需要使用此属性值：
            主表下存在多个同级分表，主表扣减分表电量的扣减顺序为：
            1) 首先扣减被转供户的电量
            2) 其次扣减实抄分表电量
            3)  再次扣减定比定量电量
            此属性用于描述多个相同计量点类型的计量点运算顺序，例如多个定量值，则应指定定量间的顺序，计算主表的实际电量根据顺序扣除分计量点的电量。',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `equip_group_no` varchar(32) NULL COMMENT '设备的组号,在计量点上主要用于计算变损时，描述该计量点属于哪个变组。',
  `tl_share_flag` varchar(8) NULL COMMENT '计量点是否分摊变压器损耗，当为否时，计量点不参与变损电量分摊.其值为：是、否',
  `ll_share_flag` varchar(8) NULL COMMENT '计量点是否分摊线损，当为否时，计量点不参与专线线损电量分摊。其值为：是、否',
  `tl_bill_flag` varchar(8) NULL COMMENT '计量点分摊的变损是否计费，当计量点参与变损分摊但不计费时，实际是供电企业承担了这些计量点的分摊变损。其值为：是、否',
  `ll_bill_flag` varchar(8) NULL COMMENT '计量点分摊的线损是否计费，当计量点参与线损分摊但不计费时，实际是供电企业承担了这些计量点的分摊线损。其值为：是、否',
  `ll_calc_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.34 线损计算方式分类与代码
            与有功线损计算值配合使用,用于计量点，其值为：
            1  按定比
            2  按定量',
  `ap_ll_value` double(12,4) NULL COMMENT '有功线损计算值:当计量点按定量或定比计算有功线损时，使用此属性。有功线损计算方式为定量时，则此值需为大于1的整数，为定比时此值为大于0小于1的小数，其他有功线损计算方式此值无效，统一填写0',
  `rp_ll_value` double(12,4) NULL COMMENT '无功线损计算值:当计量点按定量或定比计算无功线损时，使用此属性。按定量计算则此值需为大于1的整数，按定比值时此值为大于0小于1的小数',
  `mp_cap` double(16,6) NULL COMMENT '计量点容量:客户计量点的用电容量，通常用于客户总用电量为零时，则按照此容量值占应分摊计量点容量的比例进行分摊变损线损损耗',
  `ll_share_value` double(12,4) NULL COMMENT '线损分摊协议值:用于根据用户自定协议分摊线损，当多个计量点分摊线损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的线损为总线损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `tl_share_value` double(12,4) NULL COMMENT '变损分摊协议值:用于根据用户自定协议分摊变损，当多个计量点分摊变损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的变损为总变损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `pt_ap_loss` bigint(20) NULL COMMENT '对计量点加的pt有功损耗',
  `pt_rp_loss` bigint(20) NULL COMMENT '对计量点加的pt无功损耗',
  `mp_ap_t_pq` bigint(20) NULL COMMENT '计量点的合计有功售电量，为计量点电量的有功计费电量汇总值，含分摊的各无功损耗,主要用于统计线路、台区的无功电量',
  `t_rpq` bigint(20) NULL COMMENT '计量点的合计无功电量，为计量点电量的有功电量汇总值，含分摊的各有功损耗,主要用于统计线路、台区的无功电量',
  `data_src` varchar(32) NULL COMMENT '标识数据来源是客户变更或者当前的客户档案',
  `rela_app_no` varchar(16) NULL COMMENT '产生快照时，描述该信息的数据产生来源，如果来源是客户变更，此指产生客户变更信息的流程申请编号，来源于当前的客户模型的，此编号可不填写',
  `chg_date` datetime NULL COMMENT '当数据来源是客户变更时的变更日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `app_code` varchar(20) NULL,
  `usage_type_code` varchar(8) NULL COMMENT '计量点用途',
  `run_date` date NULL COMMENT '计量点投运日期',
  `deal_flag` int(11) NULL COMMENT '1参与市场化交易；0不参与市场化交易。默认为0不参与',
  `trans_dist_prc_code` varchar(32) NULL COMMENT '输配电价码',
  `ts_flag` int(11) NULL COMMENT '峰谷标志：输配电价是否执行峰谷,0否,1是',
  `settlement_type` varchar(36) NULL COMMENT '交易品种',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_mp_pq` (
  `id` bigint(20) NOT NULL COMMENT '计量点电量标识',
  `mp_para_snap_id` bigint(20) NULL COMMENT '计量点计费参数快照实体内部唯一标识',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `ap_pq_read` bigint(20) NULL COMMENT '计量点各时段有功抄见电量',
  `rpq_read` bigint(20) NULL COMMENT '计量点各时段无功抄见电量',
  `dmd_read` double(16,6) NULL COMMENT '抄见需量:计量点抄见需量示数×综合倍率的结果值',
  `read_pq_tsr` double(10,6) NULL COMMENT '抄见电量时段比例:计量点各时段有功抄见电量占计量点有功总电量的比值，为小于等于1的数值',
  `flaten_apq` bigint(20) NULL COMMENT '各时段调平后的抄见有功电量，单时段或各时段电量平衡的计量点此值等于抄见电量。例如当总抄见<>峰+平+谷，根据调平的规则，使调平后的总抄见=峰抄见+平抄见+谷抄见',
  `adj_read_tsr` double(10,6) NULL COMMENT '调平抄见时段比例:抄见电量各时段调平后，各时段占计量点总电量的比例',
  `remain_read_apq` bigint(20) NULL COMMENT '各时段有功抄见电量扣除分表有功电量后剩余的抄见电量',
  `remain_read_rpq` bigint(20) NULL COMMENT '各时段无功抄见电量扣除分表无功电量后剩余的抄见电量',
  `rp_read_tsr` double(10,6) NULL COMMENT '剩余抄见电量时段比例:计量点各时段剩余有功电量占计量点剩余总电量（计量点扣除转供和下级计量点的抄见电量）的比例，为小于等于1的数值',
  `ap_pq_deduct` bigint(20) NULL COMMENT '各时段扣除分表、转供计量点的有功电量',
  `rpq_deduct` bigint(20) NULL COMMENT '各时段扣除分表、转供计量点的无功电量',
  `ap_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铁损',
  `rp_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铁损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `ap_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铜损',
  `rp_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铜损',
  `ap_tl` bigint(20) NULL COMMENT '有功铁损+有功铜损',
  `rp_tl` bigint(20) NULL COMMENT '无功铁损+无功铜损',
  `ap_ll` bigint(20) NULL COMMENT '计量点各时段分摊的有功线损',
  `rp_ll` bigint(20) NULL COMMENT '计量点各时段分摊的无功线损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `pt_ap_loss` bigint(20) NULL COMMENT '对计量点加的pt有功损耗',
  `pt_rp_loss` bigint(20) NULL COMMENT '对计量点加的pt无功损耗',
  `spec_apq` bigint(20) NULL COMMENT '协议电量',
  `settle_apq` bigint(20) NULL COMMENT '计量点各时段有功计费电量，为剩余抄见电量与分摊的有功变线损电量之和',
  `settle_rpq` bigint(20) NULL COMMENT '计量点各时段无功计费电量，为剩余抄见电量与分摊的无功变线损电量之和',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_mp_pq_arc` (
  `id` bigint(20) NOT NULL COMMENT '计量点电量标识',
  `mp_para_snap_id` bigint(20) NULL COMMENT '计量点计费参数快照实体内部唯一标识',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `ap_pq_read` bigint(20) NULL COMMENT '计量点各时段有功抄见电量',
  `rpq_read` bigint(20) NULL COMMENT '计量点各时段无功抄见电量',
  `dmd_read` double(16,6) NULL COMMENT '抄见需量:计量点抄见需量示数×综合倍率的结果值',
  `read_pq_tsr` double(10,6) NULL COMMENT '抄见电量时段比例:计量点各时段有功抄见电量占计量点有功总电量的比值，为小于等于1的数值',
  `flaten_apq` bigint(20) NULL COMMENT '各时段调平后的抄见有功电量，单时段或各时段电量平衡的计量点此值等于抄见电量。例如当总抄见<>峰+平+谷，根据调平的规则，使调平后的总抄见=峰抄见+平抄见+谷抄见',
  `adj_read_tsr` double(10,6) NULL COMMENT '调平抄见时段比例:抄见电量各时段调平后，各时段占计量点总电量的比例',
  `remain_read_apq` bigint(20) NULL COMMENT '各时段有功抄见电量扣除分表有功电量后剩余的抄见电量',
  `remain_read_rpq` bigint(20) NULL COMMENT '各时段无功抄见电量扣除分表无功电量后剩余的抄见电量',
  `rp_read_tsr` double(10,6) NULL COMMENT '剩余抄见电量时段比例:计量点各时段剩余有功电量占计量点剩余总电量（计量点扣除转供和下级计量点的抄见电量）的比例，为小于等于1的数值',
  `ap_pq_deduct` bigint(20) NULL COMMENT '各时段扣除分表、转供计量点的有功电量',
  `rpq_deduct` bigint(20) NULL COMMENT '各时段扣除分表、转供计量点的无功电量',
  `ap_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铁损',
  `rp_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铁损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `ap_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铜损',
  `rp_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铜损',
  `ap_tl` bigint(20) NULL COMMENT '有功铁损+有功铜损',
  `rp_tl` bigint(20) NULL COMMENT '无功铁损+无功铜损',
  `ap_ll` bigint(20) NULL COMMENT '计量点各时段分摊的有功线损',
  `rp_ll` bigint(20) NULL COMMENT '计量点各时段分摊的无功线损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `pt_ap_loss` bigint(20) NULL COMMENT '对计量点加的pt有功损耗',
  `pt_rp_loss` bigint(20) NULL COMMENT '对计量点加的pt无功损耗',
  `spec_apq` bigint(20) NULL COMMENT '协议电量',
  `settle_apq` bigint(20) NULL COMMENT '计量点各时段有功计费电量，为剩余抄见电量与分摊的有功变线损电量之和',
  `settle_rpq` bigint(20) NULL COMMENT '计量点各时段无功计费电量，为剩余抄见电量与分摊的无功变线损电量之和',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_pf_amt` (
  `id` bigint(20) NOT NULL COMMENT '功率因数调整电费标识',
  `prc_amt_id` bigint(20) NULL COMMENT '用户电价电费标识',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `adj_amt` double(18,2) NULL COMMENT '参与调整电费金额:参与功率因数调整的电费金额，目前规则此值为目录电度电费、基本电费、价内代征电费之和',
  `adj_factor` double(10,6) NULL COMMENT '功率因数调整系数:功率因数调整系数',
  `pf_adj_amt` double(18,2) NULL COMMENT '功率因数调整电费:功率因数调整电费',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_pf_amt_arc` (
  `id` bigint(20) NOT NULL COMMENT '功率因数调整电费标识',
  `prc_amt_id` bigint(20) NULL COMMENT '用户电价电费标识',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `adj_amt` double(18,2) NULL COMMENT '参与调整电费金额:参与功率因数调整的电费金额，目前规则此值为目录电度电费、基本电费、价内代征电费之和',
  `adj_factor` double(10,6) NULL COMMENT '功率因数调整系数:功率因数调整系数',
  `pf_adj_amt` double(18,2) NULL COMMENT '功率因数调整电费:功率因数调整电费',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_pf_std` (
  `id` bigint(20) NOT NULL COMMENT '功率因数标准标识',
  `para_vn` bigint(20) NULL,
  `pf_std_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.27 功率因数考核标准代码,
            0	不考核
            1	考核标准0.8
            2	考核标准0.85
            3	考核标准0.9',
  `pf` double(10,6) NULL COMMENT '功率因数:功率因数',
  `adj_factor` double(10,6) NULL COMMENT '调整系数:功率因数调整系数',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_pl_amt` (
  `id` bigint(20) NOT NULL COMMENT '代征电费标识',
  `prc_amt_id` bigint(20) NULL COMMENT '用户电价电费标识',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `pl_type` varchar(8) NULL COMMENT '目录代征或者输配代征，目录代征此字段为00或空，输配代征为01',
  `pl_code` varchar(8) NOT NULL,
  `pl_pq` bigint(20) NULL COMMENT '代征电量:代征电量',
  `pl_prc` double(12,8) NULL COMMENT '代征单价:代征单价',
  `pl_amt` double(18,2) NULL COMMENT '代征电费金额:代征电费金额',
  `disp_sn` int(11) NULL COMMENT '显示序号，显示代征时可用于排序',
  `prc_io_flag` varchar(32) NULL COMMENT '价内代征：参与力率电费计算；价外代征：不参与力率电费计算；只统计不参与计算(如电铁还贷)',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `pl_sort_code` varchar(4) NULL COMMENT '分类，0或者空是代征，1上网环节线损费，2 系统运行费，3其他，（2和3一起展示）',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_pl_amt_arc` (
  `id` bigint(20) NOT NULL COMMENT '代征电费标识',
  `prc_amt_id` bigint(20) NULL COMMENT '用户电价电费标识',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `pl_type` varchar(8) NULL COMMENT '目录代征或者输配代征，目录代征此字段为00或空，输配代征为01',
  `pl_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.25 代收费用项目分类与代码，但不包括电铁还贷',
  `pl_pq` bigint(20) NULL COMMENT '代征电量:代征电量',
  `pl_prc` double(12,8) NULL COMMENT '代征单价:代征单价',
  `pl_amt` double(18,2) NULL COMMENT '代征电费金额:代征电费金额',
  `disp_sn` int(11) NULL COMMENT '显示序号，显示代征时可用于排序',
  `prc_io_flag` varchar(32) NULL COMMENT '价内代征：参与力率电费计算；价外代征：不参与力率电费计算；只统计不参与计算(如电铁还贷)',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `pl_sort_code` varchar(4) NULL COMMENT '分类，0或者空是代征，1上网环节线损费，2 系统运行费，3其他，（2和3一起展示）',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_pl_item` (
  `id` bigint(20) NOT NULL COMMENT '代征项内部标识,版本发生变化时，此标识变化',
  `para_vn` bigint(20) NULL,
  `pl_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.25 代收费用项目分类与代码',
  `pl_name` varchar(256) NULL COMMENT '代征项名称',
  `pl_abbr` varchar(32) NULL COMMENT '代征项简称',
  `prc_io_flag` varchar(32) NULL COMMENT '价内代征：参与力率电费计算；价外代征：不参与力率电费计算；只统计不参与计算(如电铁还贷)',
  `disp_sn` int(11) NULL COMMENT '显示多个代征时，可根据习惯设定显示的顺序',
  `time_flag` int(11) NULL COMMENT '分时标志(0为否,1为是)',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `pl_sort_code` varchar(4) NULL COMMENT '分类，0或者空是代征，1上网环节线损费，2 系统运行费，3其他，（2和3一起展示）',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_pl_prc` (
  `id` bigint(20) NOT NULL COMMENT '代征电价唯一标识，电价版本发生变化时，此标识变化',
  `pl_id` bigint(20) NULL COMMENT '代征项内部标识,版本发生变化时，此标识变化',
  `pl_prc` double(12,8) NULL,
  `prc_ts_remark` varchar(256) NULL COMMENT '代征电价说明',
  `prc_ti_code` varchar(8) NULL COMMENT '电价时段：如尖峰、峰、平、谷、脊谷',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `ref_ts_flag` varchar(4) NULL COMMENT '基准时段标志，用于根据比例或浮动值维护其他时段时，基于此标识为“是”的进行维护',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_prc_scope` (
  `id` bigint(20) NOT NULL COMMENT '执行范围标志,版本发生变化时，此标识变化',
  `cat_prc_id` bigint(20) NULL COMMENT '目录电价唯一标识，版本发生变化时，此标识变化',
  `policy_type_code` varchar(8) NULL COMMENT '丰枯、采暖（季节峰谷）、阶梯',
  `range_type_code` varchar(8) NULL COMMENT '对于丰枯指：丰水期、枯水期、平水期；对采暖（季节峰谷）指采暖期、非采暖期；阶梯电价指：第一级、第二级、第三级,目录电价中按范围执行标志为"否"的，则此值无效。',
  `bgn_value` bigint(20) NULL COMMENT '如是丰枯、采暖是指该范围期起始月份，对于阶梯指起始电量',
  `end_value` bigint(20) NULL COMMENT '如是丰枯、采暖是指该范围期结束月份，对于阶梯指结束电量',
  `ref_range_flag` varchar(8) NULL COMMENT '标志为是否基准；丰枯政策基准通常指平水期（执行范围分类）；阶梯政策其基准通常指第一级；采暖政策通常指非采暖期',
  `range_remark` varchar(256) NULL COMMENT '备注',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_rs_base_amt` (
  `id` bigint(20) NOT NULL COMMENT '退补基本电费标识',
  `rs_prc_amt_id` bigint(20) NULL COMMENT '本实体唯一标识',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `month_cap_pq` double(18,6) NULL COMMENT '月千伏安电量',
  `ba_type_code` varchar(8) NULL COMMENT '容量、需量',
  `sort_det` varchar(8) NULL COMMENT '根据业务需要基本电费可以继续细分，例如需量细分为：需量核定值基数内、超基数需量、需量加损等。业务上不要求细分的，此属性无效直接填写基本电费分类。',
  `ba_value` double(16,6) NULL COMMENT '基本电费计费量值:基本电费计费量值',
  `cap_pq` bigint(20) NULL COMMENT '容量电量:根据需求信息类要求添加',
  `base_prc` double(12,8) NULL COMMENT '基本电价:基本电费的单价',
  `ba` double(18,2) NULL COMMENT '基本电费金额:基本电费金额，为基本电费结算值×基本电价',
  `calc_id` bigint(20) NULL COMMENT '退补电量电费合到某笔电费出账或单独发行时，对应的电费标识号',
  `app_no` varchar(16) NULL COMMENT '退补流程实例的唯一标识',
  `effect_flag` varchar(8) NULL COMMENT '该退补数据是否已经经过流程审批完成，如果退补流程处理完成，电量电费计算程序可以处理。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `remark` varchar(255) NULL COMMENT '备注',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_rs_cons_rela` (
  `id` bigint(20) NOT NULL COMMENT '退补关系用户表唯一标识',
  `app_code` varchar(16) NOT NULL COMMENT '申请编号，退补流程的唯一标识。',
  `cons_id` bigint(20) NOT NULL COMMENT '用电客户的内部唯一标识',
  `arc_calc_id` bigint(20) NULL COMMENT '全减某笔电费的对应的用户快照标识',
  `calc_id` bigint(20) NULL COMMENT '全减用户电费对应冲红的用户快照标识',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_rs_kwh_amt` (
  `id` bigint(20) NOT NULL COMMENT '实体的唯一标识',
  `rs_prc_amt_id` bigint(20) NULL COMMENT '本实体唯一标识',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `settle_pq` bigint(20) NULL COMMENT '结算电量:结算电量',
  `cat_kwh_prc` double(12,8) NULL COMMENT '目录电度电价单价:目录电度电价单价',
  `cat_kwh_amt` double(18,2) NULL COMMENT '目录电度电费金额:目录电度电费金额',
  `kwh_prc` double(12,8) NULL COMMENT '电度电价单价:电度电价单价',
  `kwh_amt` double(18,2) NULL COMMENT '电度电费金额:电度电费金额',
  `calc_id` bigint(20) NULL COMMENT '退补电量电费合到某笔电费出账或单独发行时，对应的电费标识号',
  `app_no` varchar(16) NULL COMMENT '退补流程实例的唯一标识',
  `effect_flag` varchar(8) NULL COMMENT '该退补数据是否已经经过流程审批完成，如果退补流程处理完成，电量电费计算程序可以处理。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `level_inc_pq` bigint(16) NULL COMMENT '执行阶梯电价的用户计算时,记录阶梯递增的电量',
  `deal_prc` double(12,8) NULL COMMENT '交易单价',
  `deal_amt` double(18,2) NULL COMMENT '交易电费',
  `trans_dist_amt_prc` double(12,8) NULL COMMENT '输配单价',
  `trans_dist_amt` double(18,2) NULL COMMENT '输配电费',
  `ol_ll_pq_prc` double(12,8) NULL COMMENT '上网环节线损单价',
  `ol_ll_pq_amt` double(18,2) NULL COMMENT '上网环节线损电费',
  `sys_op_prc` double(12,8) NULL COMMENT '系统运行费用单价',
  `sys_op_amt` double(18,2) NULL COMMENT '系统运行电费',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_rs_log` (
  `id` bigint(20) NOT NULL COMMENT '退补用户快照标识',
  `app_code` varchar(16) NULL COMMENT '申请编号，各业务流程的唯一标识。',
  `cons_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `rs_flag` varchar(32) NULL COMMENT '0.撤销 1.参与本期电量电费计算，2.退补电量单独发行，3.直接退补电费，4.全减另发',
  `rs_date` varchar(8) NULL COMMENT '描述是哪个月的退补，主要用于统计，具体的申请日期可以通过工作流接口查询该岗位的操作日期',
  `err_date` datetime NULL COMMENT '用于对用户非政策性退补，记录差错发生日期',
  `rs_remark` varchar(4000) NULL COMMENT '备注形式说明原因',
  `merge_flag` varchar(8) NULL COMMENT '如果不合并出账则审批生效后立即出账.0合并出账，1.立即出账',
  `acct_merge_mon` varchar(6) NULL COMMENT '如果是合并出账，指定合并出账的月份。必须是大于等于本月',
  `merge_mon` varchar(6) NULL COMMENT '因为未及时审批的缘故，可能造成实际退补出账时原设定的合并出账月份计费周期已经结束，此处记录实际的出账月份，与合并出账月份可能不同。',
  `pf_flag` varchar(8) NULL COMMENT '是否参与功率因数计算',
  `tl_flag` varchar(8) NULL COMMENT '是否参与线损计算',
  `ll_flag` varchar(8) NULL COMMENT '是否参与线损计算',
  `mr_upd_flag` varchar(8) NULL COMMENT '是否需要更新示数',
  `orgn_prc_code` varchar(12) NULL,
  `orgn_prc_vn` varchar(16) NULL COMMENT '用于电价调整等政策因素引起退补，此属性描述针对该版本电价批量退补；',
  `tr_bgn` datetime NULL COMMENT '本次退补的时间范围开始日，主要用于电价调整引起的批量退补',
  `tr_end` datetime NULL COMMENT '本次退补的时间范围截止日，主要用于电价调整引起的批量退补',
  `h_amt_handle_mode` varchar(8) NULL COMMENT '1.历史电费进行全减（冲红）处理；2.退补差额',
  `calc_times` int(11) NULL COMMENT '计算次数（信息类要求）',
  `effect_flag` varchar(8) NULL COMMENT '该退补数据是否已经经过流程审批完成，如果退补流程处理完成，电量电费计算程序可以处理。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `batch_flag` varchar(8) NULL COMMENT '是否批量发行',
  `amt_ym` varchar(6) NULL COMMENT '退补年月',
  `card_adjust_flag` char(1) NULL COMMENT '是否退补到IC卡表 0否 1是',
  `rela_app_no` varchar(32) NULL COMMENT '关联申请编号',
  `rs_type` varchar(8) NULL COMMENT '退补类型(m_c_rs_type_info.rs_type)，退补日志拆分依据',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_rs_pf_amt` (
  `id` bigint(20) NOT NULL COMMENT '实体的唯一标识',
  `rs_prc_amt_id` bigint(20) NULL COMMENT '本实体唯一标识',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `adj_amt` double(18,2) NULL COMMENT '参与调整电费金额:参与功率因数调整的电费金额，目前规则此值为目录电度电费、基本电费、价内代征电费之和',
  `adj_factor` double(10,6) NULL COMMENT '功率因数调整系数:功率因数调整系数',
  `pf_adj_amt` double(18,2) NULL COMMENT '功率因数调整电费:功率因数调整电费',
  `calc_id` bigint(20) NULL COMMENT '退补电量电费合到某笔电费出账或单独发行时，对应的电费标识号',
  `app_no` varchar(16) NULL COMMENT '退补流程实例的唯一标识',
  `effect_flag` varchar(8) NULL COMMENT '该退补数据是否已经经过流程审批完成，如果退补流程处理完成，电量电费计算程序可以处理。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_rs_pl_amt` (
  `id` bigint(20) NOT NULL COMMENT '退补代征电费标识',
  `rs_prc_amt_id` bigint(20) NULL COMMENT '本实体唯一标识',
  `pl_code` varchar(32) NULL,
  `disp_sn` int(11) NULL COMMENT '显示序号，显示代征时可用于排序',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `pl_prc` double(12,8) NULL COMMENT '代征单价:代征单价',
  `pl_amt` double(18,2) NULL COMMENT '代征电费金额:代征电费金额',
  `pl_pq` bigint(20) NULL COMMENT '代征电量:代征电量',
  `prc_io_flag` varchar(32) NULL COMMENT '价内代征：参与力率电费计算；价外代征：不参与力率电费计算；只统计不参与计算(如电铁还贷)',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷',
  `calc_id` bigint(20) NULL COMMENT '退补电量电费合到某笔电费出账或单独发行时，对应的电费标识号',
  `app_no` varchar(16) NULL COMMENT '退补流程实例的唯一标识',
  `effect_flag` varchar(8) NULL COMMENT '该退补数据是否已经经过流程审批完成，如果退补流程处理完成，电量电费计算程序可以处理。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `pl_sort_code` varchar(8) NULL COMMENT '分类，0或者空是代征，1上网环节运行费，2 系统运行费，3其他，（2和3一起展示）',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_rs_pq` (
  `id` bigint(20) NOT NULL COMMENT '退补电量标识',
  `rs_id` bigint(20) NULL COMMENT '退补用户快照标识',
  `mp_id` bigint(20) NULL COMMENT '计量点的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `meter_id` bigint(20) NULL COMMENT '电能表标识',
  `t_factor` double(10,2) NULL COMMENT '综合倍率:综合倍率',
  `read_type_code` varchar(8) NULL COMMENT '示数类型，引用营销标准代码集5110.75电能表示数类型分类与代码，并包括：
            需量(尖峰)
            需量(峰)
            需量(平)
            需量(谷)',
  `rs_pq` bigint(20) NULL COMMENT '退补电量',
  `remain_avail_pq` bigint(20) NULL COMMENT '退补电量未被计费代码处理的电量',
  `person_resp_no` varchar(32) NULL COMMENT '造成该笔退补的责任人，流程中确定',
  `app_no` varchar(16) NULL COMMENT '退补流程实例的唯一标识',
  `effect_flag` varchar(8) NULL COMMENT '该退补数据是否已经经过流程审批完成，如果退补流程处理完成，电量电费计算程序可以处理。',
  `rs_prc_remark` varchar(256) NULL COMMENT '针对退补用户的电价电费输入的备注',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_rs_prc_amt` (
  `id` bigint(20) NOT NULL COMMENT '本实体唯一标识',
  `rs_id` bigint(20) NULL COMMENT '退补用户快照标识',
  `prc_id` bigint(20) NULL COMMENT '用户电价的唯一标识，产生规则为流水号',
  `cons_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `prc_code` varchar(16) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.23 电度电价分类与代码',
  `rs_para_vn` bigint(20) NULL COMMENT '计算参数版本号:计算参数版本号',
  `pa_type_code` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.106 电费类别代码',
  `trade_type_code` varchar(8) NULL COMMENT '行业类别，目前使用国民经济行业分类与代码 （GB/T 4754－2002）',
  `level_num` int(11) NULL COMMENT '用于描述阶梯电价，非阶梯电价此值为1',
  `ap_tl` bigint(20) NULL COMMENT '有功变损:有功变损，（信息类要求）',
  `rp_tl` bigint(20) NULL COMMENT '无功变损:无功变损，（信息类要求）',
  `ap_ll` bigint(20) NULL COMMENT '有功线损:有功线损，（信息类要求）',
  `rp_ll` bigint(20) NULL COMMENT '无功线损:无功线损，（信息类要求）',
  `rpq` bigint(20) NULL COMMENT '无功电量:无功电量，（信息类要求）',
  `t_settle_pq` bigint(20) NULL COMMENT '总结算电量:该电价码该级数各时段结算电量合计值',
  `t_amt` double(18,2) NULL COMMENT '总结算电费:该电价码该级数各时段电度电费、力率电费、基本电费的合计值',
  `t_cat_kwh_amt` double(18,2) NULL COMMENT '总目录电度电费:该电价码该级数各时段目录电度电费合计值',
  `t_kwh_amt` double(18,2) NULL COMMENT '总电度电费:该电价码该级数各时段电度电费合计值',
  `t_pl_amt` double(18,2) NULL COMMENT '总代征电费:该电价码该级数各项代征电费合计值',
  `effect_flag` varchar(8) NULL COMMENT '该退补数据是否已经经过流程审批完成，如果退补流程处理完成，电量电费计算程序可以处理。',
  `person_resp_no` varchar(32) NULL COMMENT '造成该笔退补的责任人，流程中确定',
  `calc_id` bigint(20) NULL COMMENT '退补电量电费合到某笔电费出账或单独发行时，对应的电费标识号',
  `app_no` varchar(16) NULL COMMENT '退补流程实例的唯一标识',
  `src_code` varchar(8) NULL COMMENT '电价的数据来源：当前档案、电费台账、电价版本',
  `ts_flag` varchar(8) NULL COMMENT '是否执行峰谷标志：是、否',
  `fe_flag` varchar(8) NULL COMMENT '是否执行丰、平、枯水期标志，1：是，0：否',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类引用国家电网公司营销管',
  `arc_prc_snap_id` bigint(20) NULL COMMENT '台账中用户电价快照的唯一标识',
  `arc_ym` varchar(6) NULL COMMENT '退补电费按台账退补时，选择的电费年月',
  `arc_calc_id` bigint(20) NULL COMMENT '标记为一笔台账电费',
  `rela_prc_id` bigint(20) NULL COMMENT '按台账退补时，是台账的prc_id;当前档案和电价表',
  `level_inc_pq` bigint(16) NULL COMMENT '执行阶梯电价的用户计算时，记录阶梯递增的电量',
  `rs_prc_remark` varchar(256) NULL COMMENT '针对退补用户的电价电费输入的备注',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `range_type_code` varchar(8) NULL COMMENT '执行范围',
  `amt_type` varchar(32) NULL COMMENT '电费类别，码表calcAmtType',
  `deal_amt` double(18,2) NULL COMMENT '交易电费',
  `t_trans_dist_amt` double(18,2) NULL COMMENT '输配电费',
  `t_ol_ll_pq_amt` double(18,2) NULL COMMENT '上网环节线损电费',
  `t_sys_op_amt` double(18,2) NULL COMMENT '系统运行电费',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_tl_std` (
  `id` bigint(20) NOT NULL COMMENT '变压器变损参数标识，版本变化时变化',
  `para_vn` bigint(20) NULL,
  `tl_no` varchar(32) NULL COMMENT '变压器变损参数编号，供外部引用，版本变化时此编号不变',
  `cap` double(16,6) NULL COMMENT '容量:容量',
  `model_code` varchar(8) NULL COMMENT '型号',
  `ap_el_loss` double(12,4) NULL COMMENT '有功空载损耗:有功空载损耗',
  `ap_load_loss` double(12,4) NULL COMMENT '有功负载损耗:有功负载损耗',
  `rp_el_loss` double(12,4) NULL COMMENT '无功空载损耗:无功空载损耗',
  `rp_load_loss` double(12,4) NULL COMMENT '无功负载损耗:无功负载损耗',
  `ap_loss_factor` double(12,4) NULL COMMENT '有功损耗系数:有功损耗系数',
  `k_value` double(12,4) NULL COMMENT 'K值:K值',
  `elc_pct` double(10,6) NULL COMMENT '空载电流的百分比:空载电流的百分比',
  `scv_pct` double(10,6) NULL COMMENT '短路电压的百分比:短路电压的百分比,变压器的短路电压百分数是当变压器一侧短路，而另一侧通以额定电流时的电压，此电压占其额定电压百分比',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `volt_code` varchar(8) NULL COMMENT '电压等级代码',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_tl_std_table` (
  `id` bigint(20) NOT NULL COMMENT '查表变损电量标识,版本发生变化时，此属性变化',
  `para_vn` bigint(20) NULL,
  `tl_no` varchar(16) NULL COMMENT '查表变损参数编号，供外部引用，版本变化时此编号不变',
  `model_code` varchar(8) NULL COMMENT '型号',
  `volt_code` varchar(8) NULL COMMENT '电压等级代码',
  `cap` double(16,6) NULL COMMENT '容量:容量',
  `pq_bgn_value` bigint(20) NULL COMMENT '电量区间起始值',
  `pq_end_value` bigint(20) NULL COMMENT '电量区间结束值',
  `ap_loss` bigint(20) NULL COMMENT '有功损耗',
  `rp_loss` bigint(20) NULL COMMENT '无功损耗',
  `idu_flag` varchar(32) NULL COMMENT '标注电费计算标准参数维护时实体信息变动方式，例如：增加的电价，变动标识为“增加”，删除时的变动标识为“删除”，修改时的变动标识为“修改”。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_tran_chg_snap` (
  `id` bigint(20) NOT NULL COMMENT '变压器停启记录快照标识',
  `tran_snap_id` bigint(20) NULL COMMENT '变压器快照标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `chg_remark` varchar(8) NULL COMMENT '设备的变更说明
            01 新装、02 停用、03 启用、04 拆除，05 减容，06 减容恢复',
  `inst_date` datetime NULL COMMENT '设备的安装日期',
  `frst_run_date` datetime NULL COMMENT '设备首次运行的日期',
  `actual_start_date` datetime NULL COMMENT '设备的本次业务实际的启用日期',
  `actual_stop_use_date` datetime NULL COMMENT '设备的本次业务实际的停用日期',
  `plan_start_date` datetime NULL COMMENT '设备申请的计划恢复日期，如暂停或临时减容业务时，指本条设备的计划恢复的日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_tran_chg_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '变压器停启记录快照标识',
  `tran_snap_id` bigint(20) NULL COMMENT '变压器快照标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `chg_remark` varchar(8) NULL COMMENT '设备的变更说明
            01 新装、02 停用、03 启用、04 拆除，05 减容，06 减容恢复',
  `inst_date` datetime NULL COMMENT '设备的安装日期',
  `frst_run_date` datetime NULL COMMENT '设备首次运行的日期',
  `actual_start_date` datetime NULL COMMENT '设备的本次业务实际的启用日期',
  `actual_stop_use_date` datetime NULL COMMENT '设备的本次业务实际的停用日期',
  `plan_start_date` datetime NULL COMMENT '设备申请的计划恢复日期，如暂停或临时减容业务时，指本条设备的计划恢复的日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_tran_snap` (
  `id` bigint(20) NOT NULL COMMENT '变压器快照标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `ym` varchar(6) NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `tl_ba_calc_time` datetime NULL COMMENT '变损、基本电费程序规则执行时间',
  `equip_id` bigint(20) NULL COMMENT '设备的唯一标识，变更的时候用于对应线损模型中的变压器唯一标识',
  `ms_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.17电源用途分类与代码',
  `run_status_code` varchar(8) NULL COMMENT '01 运行、02  停用、03 拆除',
  `chg_cap` double(16,6) NULL COMMENT '变动容量:此属性针对以下情况设计
            减容期满后的用户以及新装、增容用户，二年内不得申办减容或暂停。如确需继续办理减容或暂停的，减少或暂停部分容量的基本电费应按百分之五十计算收取
            本属性存储应减少收取的容量，即实际收取的容量等于铭牌容量减去变动容量',
  `due_date` datetime NULL COMMENT '此属性针对以下情况设计
            减容期满后的用户以及新装、增容用户，二年内不得申办减容或暂停。如确需继续办理减容或暂停的，减少或暂停部分容量的基本电费应按百分之五十计算收取
            本属性记录继续减容或暂停到期日期，到期日期后变动容量则不生效了，仍按铭牌容量收取基本电费。',
  `model_code` varchar(32) NULL COMMENT '设备的型号',
  `k_value` double(12,4) NULL COMMENT 'K值:K值',
  `pr` varchar(8) NULL COMMENT '设备的产权说明
            01 局属、02 用户',
  `rp_tl_spec_value` double(12,4) NULL COMMENT '无功变损协议值:用于协议值法计算变损',
  `ap_tl_spec_value` double(12,4) NULL COMMENT '有功变损协议值:用于协议值法计算变损',
  `tl_alg_code` varchar(8) NULL COMMENT '变损算法标志：公式法、查表法、协议值 . 引用 5110.30 营销代码标准 第30部分 变损计算方式分类与代码',
  `tl_no` varchar(16) NULL COMMENT '变压器变损参数标识',
  `para_vn` bigint(20) NULL,
  `settle_apq` bigint(20) NULL COMMENT '计量点各时段有功计费电量，为剩余抄见电量与分摊的有功变线损电量之和',
  `rpq` bigint(20) NULL COMMENT '该台变压器根据公式或查表计算变损时用到的无功电量参数值,该值为一级计量点无功抄见电量与参与计算变线损计算的退补无功电量之和',
  `ap_tl` bigint(20) NULL COMMENT '有功铁损+有功铜损',
  `rp_tl` bigint(20) NULL COMMENT '无功铁损+无功铜损',
  `ap_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铁损',
  `rp_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铁损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `ap_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铜损',
  `rp_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铜损',
  `tl_run_days` int(11) NULL COMMENT '计算变损时，计算的变压器的运行天数',
  `last_mr_date` datetime NULL COMMENT '本笔电费抄表数据中的上次抄表日期',
  `mr_date` datetime NULL COMMENT '本笔电费抄表数据中的本次抄表日期',
  `ba_trans_run_days` smallint(5) NULL COMMENT '计算基本电费时计算出该抄表周期内变压器运行天数。',
  `actual_ba_calc_mode` varchar(8) NULL COMMENT '本次基本电费计算的实际执行方式，如定价策略中容需对比，在具体某笔电费时根据规则变为容量或需量',
  `calc_cap` double(16,6) NULL,
  `base_lastmon_chgdays` smallint(5) NULL COMMENT '该变压器上月实际变更天数，因为存在计算基本电费后又停启的情况，此处需要对上月的天数进行修正。',
  `brand_cap` double(16,6) NULL COMMENT '铭牌容量:设备铭牌上登记的容量',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `plan_resume_date` date NULL COMMENT '计划恢复日期',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_e_tran_snap_arc` (
  `id` bigint(20) NOT NULL COMMENT '变压器快照标识',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `ym` mediumint(6) NOT NULL COMMENT '电费年月，如200801',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `tl_ba_calc_time` datetime NULL COMMENT '变损、基本电费程序规则执行时间',
  `equip_id` bigint(20) NULL COMMENT '设备的唯一标识，变更的时候用于对应线损模型中的变压器唯一标识',
  `ms_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.17电源用途分类与代码',
  `run_status_code` varchar(8) NULL COMMENT '01 运行、02  停用、03 拆除',
  `chg_cap` double(16,6) NULL COMMENT '变动容量:此属性针对以下情况设计                                                                                                                                                                                                                                                                  
            减容期满后的用户以及新装、增容用户，二年内不得申办减容或暂停。如确需继续办理减容或暂停的，减少或暂停部分容量的基本电费应按百分之五十计算收取                                                                                                                                                                    
            本属性存储应减',
  `due_date` datetime NULL COMMENT '此属性针对以下情况设计
            减容期满后的用户以及新装、增容用户，二年内不得申办减容或暂停。如确需继续办理减容或暂停的，减少或暂停部分容量的基本电费应按百分之五十计算收取
            本属性记录继续减容或暂停到期日期，到期日期后变动容量则不生效了，仍按铭牌容量收取基本电费。',
  `model_code` varchar(32) NULL COMMENT '设备型号',
  `k_value` double(12,4) NULL COMMENT 'K值:K值',
  `pr` varchar(8) NULL COMMENT '设备的产权说明
            01 局属、02 用户',
  `rp_tl_spec_value` double(12,4) NULL COMMENT '无功变损协议值:用于协议值法计算变损',
  `ap_tl_spec_value` double(12,4) NULL COMMENT '有功变损协议值:用于协议值法计算变损',
  `tl_alg_code` varchar(8) NULL COMMENT '变损算法标志：公式法、查表法、协议值 . 引用 5110.30 营销代码标准 第30部分 变损计算方式分类与代码',
  `tl_no` varchar(16) NULL COMMENT '变压器变损参数标识',
  `para_vn` bigint(20) NULL,
  `settle_apq` bigint(20) NULL COMMENT '计量点各时段有功计费电量，为剩余抄见电量与分摊的有功变线损电量之和',
  `rpq` bigint(20) NULL COMMENT '该台变压器根据公式或查表计算变损时用到的无功电量参数值,该值为一级计量点无功抄见电量与参与计算变线损计算的退补无功电量之和',
  `ap_tl` bigint(20) NULL COMMENT '有功铁损+有功铜损',
  `rp_tl` bigint(20) NULL COMMENT '无功铁损+无功铜损',
  `ap_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铁损',
  `rp_fe_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铁损，如规则上要求无功不分摊的，根据规则要求放在指定的某一个时段',
  `ap_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的有功铜损',
  `rp_cu_loss` bigint(20) NULL COMMENT '计量点各时段分摊的无功铜损',
  `tl_run_days` int(11) NULL COMMENT '计算变损时，计算的变压器的运行天数',
  `last_mr_date` datetime NULL COMMENT '本笔电费抄表数据中的上次抄表日期',
  `mr_date` datetime NULL COMMENT '本笔电费抄表数据中的本次抄表日期',
  `ba_trans_run_days` smallint(5) NULL COMMENT '计算基本电费时计算出该抄表周期内变压器运行天数。',
  `actual_ba_calc_mode` varchar(8) NULL COMMENT '本次基本电费计算的实际执行方式，如定价策略中容需对比，在具体某笔电费时根据规则变为容量或需量',
  `calc_cap` double(16,6) NULL COMMENT '折算容量:转供用户根据被转供用户的用电量折算的容量',
  `base_lastmon_chgdays` smallint(5) NULL COMMENT '该变压器上月实际变更天数，因为存在计算基本电费后又停启的情况，此处需要对上月的天数进行修正。',
  `brand_cap` double(16,6) NULL COMMENT '铭牌容量:设备铭牌上登记的容量',
  `plan_resume_date` date NULL COMMENT '变压器计划恢复日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_accu_g_ll_stat` (
  `id` bigint(20) NOT NULL COMMENT '供电单位累计综合线损标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `chkunit_id` bigint(20) NULL,
  `org_id` varchar(32) NULL,
  `accu_l_ppq` bigint(20) NULL COMMENT '累计有损供电量',
  `accu_l_spq` bigint(20) NULL COMMENT '销售侧的电量总和',
  `accu_l_ll_pq` bigint(20) NULL COMMENT '供电量-售电量',
  `accu_l_llr` double(20,6) NULL COMMENT '累计有损线损率:线损电量/供电量*100%',
  `accu_l_llr_idx` double(20,6) NULL COMMENT '累计有损线损率指标:累计有损线损率指标',
  `accu_l_idx_diff` double(20,6) NULL COMMENT '累计有损与指标差值:线损率-线损率指标',
  `accu_l_period_llr` double(20,6) NULL COMMENT '累计有损同期线损率:累计有损同期线损率',
  `accu_l_period_diff` double(20,6) NULL COMMENT '累计有损同比差值:当月线损率-同期线损率',
  `accu_nl_ppq` bigint(20) NULL COMMENT '累计无损供电量',
  `accu_nl_spq` bigint(20) NULL COMMENT '累计无损售电量',
  `accu_nl_ll_pq` bigint(20) NULL COMMENT '累计无损线损电量',
  `accu_nl_llr` double(20,6) NULL COMMENT '累计无损线损率:累计无损线损率',
  `accu_g_ppq` bigint(20) NULL COMMENT '累计综合供电量',
  `accu_g_spq` bigint(20) NULL COMMENT '累计综合售电量',
  `g_ll_pq` bigint(20) NULL COMMENT '累计综合线损电量',
  `g_llr` double(20,6) NULL COMMENT '累计综合线损率:累计综合线损率',
  `g_llr_idx` double(20,6) NULL COMMENT '累计综合线率指标:累计综合线率指标',
  `accu_g_idx_diff` double(20,6) NULL COMMENT '累计综合与指标差值:累计综合与指标差值',
  `accu_g_period_llr` double(20,6) NULL COMMENT '累计综合同期线损率:累计综合同期线损率',
  `accu_g_period_diff` double(20,6) NULL COMMENT '累计综合同比差值:累计综合同比差值',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `adj_ppq` bigint(20) NULL COMMENT '调整供电量',
  `adj_spq` bigint(20) NULL COMMENT '调整售电量',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_chkunit` (
  `id` bigint(20) NOT NULL COMMENT '考核单元标识',
  `chkunit_type_code` varchar(8) NULL COMMENT '考核单元分类，如线路类、台区类、电压等级类',
  `chkunit_name` varchar(256) NULL COMMENT '考核单元名称',
  `org_no` varchar(32) NULL COMMENT '考核单元的管理单位',
  `exam_flag` varchar(8) NULL COMMENT '考核标志（是、否）',
  `link_flag` varchar(8) NULL COMMENT '组合标志（是、否）',
  `resp_emp_no` varchar(32) NULL COMMENT '负责人的工号',
  `chk_cycle` varchar(8) NULL COMMENT '考核单元的考核周期，两次考核间的时间间隔，如：月、季、年等',
  `det_sort_code` varchar(8) NULL COMMENT '可在考核单元分类代码基础上，对考核单元进一步细分，如线路类细分为：线路高压线损率类、综合线路率类等，根据业务需要自行扩充',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_chkunit_comp` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `chkunit_id` bigint(20) NULL COMMENT '考核单元标识',
  `obj_id` bigint(20) NULL COMMENT '关系对象标识',
  `obj_type_code` varchar(8) NULL COMMENT '组成考核单元的是什么对象,如是线路、台区、电压等级、供电单位等',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_chkunit_ref_idx` (
  `id` bigint(20) NOT NULL COMMENT '线损指标项代码',
  `chkunit_id` bigint(20) NULL COMMENT '考核单元标识',
  `ll_idx_name` varchar(256) NULL COMMENT '线损指标项名称',
  `ll_idx_value` double(10,6) NULL COMMENT '线损指标项值:定义的考核指标值',
  `chk_cycle` varchar(8) NULL COMMENT '考核单元的考核周期，两次考核间的时间间隔，如：月、季、年等',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_g_ll_stat` (
  `id` bigint(20) NOT NULL COMMENT '供电单位综合线损标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `chkunit_id` bigint(20) NULL,
  `org_id` varchar(32) NULL,
  `l_ppq` bigint(20) NULL COMMENT '∑线路考核单元供电量',
  `l_spq` bigint(20) NULL COMMENT '∑公变台区考核单元供电量+∑专变台区供电量（没有考核表默认',
  `l_ll_pq` bigint(20) NULL COMMENT '供电量-售电量',
  `l_llr` double(20,6) NULL COMMENT '有损线损率:（损失电量/合计供电量）*100%',
  `l_llr_idx` double(20,6) NULL COMMENT '有损线损率指标:有损线损率指标',
  `l_idx_diff` double(20,6) NULL COMMENT '有损与指标差值:有损与指标差值',
  `l_period_llr` double(20,6) NULL COMMENT '有损同期线损率:当月的往年同期线损率',
  `l_period_diff` double(20,6) NULL COMMENT '有损同比差值:有损同比差值',
  `l_lm_llr` double(20,6) NULL COMMENT '有损上月线损率:有损上月线损率',
  `l_chain_diff` double(20,6) NULL COMMENT '有损环比差值:有损环比差值',
  `nl_ppq` bigint(20) NULL COMMENT '无损供电量',
  `nl_spq` bigint(20) NULL COMMENT '无损售电量',
  `nl_ll_pq` bigint(20) NULL COMMENT '无损线损电量',
  `nl_llr` double(20,6) NULL COMMENT '无损线损率:无损线损率',
  `g_ppq` bigint(20) NULL COMMENT '综合供电量',
  `g_spq` bigint(20) NULL COMMENT '综合售电量',
  `g_ll_pq` bigint(20) NULL COMMENT '综合线损电量',
  `g_llr` double(20,6) NULL COMMENT '综合线损率:综合线损率',
  `g_llr_idx` double(20,6) NULL COMMENT '综合线损率指标:综合线损率指标',
  `g_idx_diff` double(20,6) NULL COMMENT '综合与指标差值:综合与指标差值',
  `g_period_llr` double(20,6) NULL COMMENT '综合同期线损率:综合同期线损率',
  `g_period_diff` double(20,6) NULL COMMENT '综合同比差值:综合同比差值',
  `g_llr_lm` double(20,6) NULL COMMENT '综合上月线损率:综合上月线损率',
  `g_chain_diff` double(20,6) NULL COMMENT '综合环比差值:综合环比差值',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `adj_ppq` bigint(20) NULL COMMENT '调整供电量',
  `adj_spq` bigint(20) NULL COMMENT '调整售电量',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_io_mp` (
  `id` bigint(20) NOT NULL COMMENT '计量点用于计量流入流出线损考核单元电量的内部标识号',
  `chkunit_id` bigint(20) NULL COMMENT '考核单元标识',
  `mp_id` bigint(20) NULL COMMENT '容器所属的计量点唯一标识号',
  `io_id` bigint(20) NULL COMMENT '流入流出标志:标识是流入还是流出,值为0和1',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `gspq_comp_type` varchar(8) NULL COMMENT '供售电量组成，01 供电量组成；02 售电量组成',
  `data_src` varchar(8) NULL COMMENT '数据来，01 单独配置的计量点；02 系统自动关联档案',
  `meter_read_type` varchar(8) NULL COMMENT '电表示数类型，01 有功总（正）；02 有功总（反）',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_line` (
  `id` bigint(20) NOT NULL COMMENT '线路的系统内部唯一标识',
  `xlst_id` bigint(20) NULL COMMENT '线路实体唯一标识',
  `line_no` varchar(16) NULL COMMENT '线路的编码',
  `line_name` varchar(256) NULL COMMENT '线路名称',
  `org_no` varchar(32) NULL COMMENT '线路管理单位',
  `volt_code` varchar(8) NULL COMMENT '线路电压',
  `wire_spec_code` varchar(32) NULL COMMENT '导线规格',
  `wire_len` double(12,4) NULL COMMENT '导线长度:导线长度,量纲单位：米',
  `subline_flag` varchar(8) NULL COMMENT '标识是否支线：是、否',
  `chg_date` datetime NULL COMMENT '线路最后的变更时间',
  `ln_flag` varchar(8) NULL COMMENT '有损无损标志：是、否',
  `rural_grid_flag` varchar(8) NULL COMMENT '农网标志：是、否',
  `run_status_code` varchar(8) NULL COMMENT '标识线路当前状态：运行、停用、拆除。',
  `cons_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `ll_calc_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.34 线损计算方式分类与代码
            0	不计算
            1	按定比
            2	按定量
            3	按标准公式',
  `ap_ll_value` double(12,4) NULL COMMENT '有功线损计算值:当线路按定量或定比计算有功线损时，使用此属性。有功线损计算方式为定量时，则此值需为大于1的整数，为定比时此值为大于0小于1的小数，其他有功线损计算方式此值无效，统一填写0',
  `rp_ll_value` double(12,4) NULL COMMENT '无功线损计算值:当线路按定量或定比计算无功线损时，使用此属性。按定量计算则此值需为大于1的整数，按定比值时此值为大于0小于1的小数',
  `unit_resi` double(12,4) NULL COMMENT '单位长度线路电阻:单位长度线路电阻，按照公式计算线损用,计量单位：欧姆',
  `unit_reac` double(12,4) NULL COMMENT '单位长度线路电抗:单位长度线路电抗，按照公式计算线损用,单位:欧姆',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `remark` varchar(4000) NULL COMMENT '备注:可以维护供电区域等备注信息',
  `GENERATRIX_FLAG` varchar(16) NULL COMMENT '是否母线',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_line_rela` (
  `id` bigint(20) NOT NULL COMMENT '线路关系唯一标识',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `link_line_id` bigint(20) NULL COMMENT '相关线路的标识',
  `cascade_flag` varchar(8) NOT NULL COMMENT '标明当前生效的线路级联关系,0.是，1.否',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_line_tg_rela` (
  `id` bigint(20) NOT NULL COMMENT '线路台区关系内部标识',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `rela_flag` varchar(8) NULL COMMENT '当前线路与台区间是多对多关系，但当前生效的只有一个,0.否，1.是',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_ll_comp` (
  `id` bigint(20) NOT NULL COMMENT '线路线损率构成情况数据标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `line_no` varchar(16) NULL COMMENT '每条线路在系统中的编码号',
  `line_name` varchar(256) NULL COMMENT '每条线路的名称',
  `line_supply_pq` bigint(20) NULL COMMENT '线路供电量:该条线路所有供电点电量之和',
  `pubtran_ppq` bigint(20) NULL COMMENT '公变供电量:公用变压器下的所有供电点电量之和',
  `pubtran_spq` bigint(20) NULL COMMENT '公变售电量:公变售电量',
  `pubtrans_ll_pq` bigint(20) NULL COMMENT '公变线损电量:公变线损电量',
  `pubtrans_llr` double(20,6) NULL COMMENT '公变线损率:（公用变压器供电量总和-该公变售电量）/公用变压器供电量',
  `priv_tran_spq` bigint(20) NULL COMMENT '专变售电量:专用变压器的销售电量之和',
  `tg_spq` bigint(20) NULL COMMENT '台区售电量:台区售电量',
  `hv_lpq` bigint(20) NULL COMMENT '高压侧损失电量:高压侧供电量－高压侧售电量',
  `hv_lr` double(20,6) NULL COMMENT '高压侧线损率:高压侧线损电量／高压侧供电量×100%',
  `g_ll_pq` bigint(20) NULL COMMENT '线路综合线损电量:供电量－售电量',
  `g_llr` double(20,6) NULL COMMENT '线路综合线损率:综合线损电量／供电量×100%',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `chkunit_org_no` varchar(32) NULL COMMENT '考核单元单位',
  `resp_emp_no` varchar(32) NULL COMMENT '责任人',
  `pub_tran_num` mediumint(9) NULL COMMENT '公变个数',
  `priv_tran_num` mediumint(9) NULL COMMENT '专变个数',
  `pubtran_num` int(11) NULL COMMENT '公变个数',
  `annual_accu_hv_lr` double(20,6) NULL COMMENT '年累计高压线损率:年累计线损电量/年累计供电量×100%',
  `period_hv_lr` double(20,6) NULL COMMENT '同期高压线损率',
  `l_lm_hv_lr` double(20,6) NULL COMMENT '上月高压线损率',
  `annual_accu_g_llr` double(20,6) NULL COMMENT '年累计综合线损率',
  `period_g_llr` double(20,6) NULL COMMENT '同期综合线损率',
  `l_lm_g_llr` double(20,6) NULL COMMENT '上月综合线损率',
  `hv_lr_idx` double(20,6) NULL COMMENT '高压线损率指标',
  `g_llr_idx` double(20,6) NULL COMMENT '综合线损率指标',
  `line_num` int(11) NULL COMMENT '线路个数',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  `bulk_lpq` bigint(20) NULL COMMENT '趸购损失电量',
  `io_mp_spq` bigint(20) NULL COMMENT '配置计量点售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_ll_stat` (
  `id` bigint(20) NOT NULL COMMENT '报表统计记录的标识',
  `stat_sort_code` varchar(8) NULL COMMENT '分为台区电量统计、线路电量统计、考核单元电量统计、线损报表统计等，可自行扩充',
  `rpt_no` varchar(16) NULL COMMENT '当统计类别为“线损报表统计”时，统计报表的编号',
  `rpt_name` varchar(256) NULL COMMENT '当统计类别为“线损报表统计”时，统计报表的名称',
  `org_no` varchar(32) NULL COMMENT '报表的统计数据所属供电单位',
  `sub_org_flag` varchar(8) NULL COMMENT '报表统计时，是否包含当前单位的下级单位',
  `period_code` varchar(8) NULL COMMENT '报表的考核周期，如年、季、月、日、时间段等，分别代表按年统计、按季统计、按月统计、按日统计、按时间段统计',
  `range_obj_sort` varchar(8) NULL COMMENT '用于线损统计时统计供电单位下级范围，例如统计某单位的变电站的分压线损，此处填写0（变电站）',
  `range_id` bigint(20) NULL COMMENT '例如统计某单位的变电站的分压线损，此处填写统计的变电站的标识',
  `fore_flag` varchar(8) NULL COMMENT '用于区分统计结果是测算线路综合线损率还是根据实际抄表售电量数据统计综合线损率，其值分为1.是、0.否',
  `bgn_date` date NULL COMMENT '年报填写年份，如2007，月报填写具体月份如200808，季报填写年度+季度,如20081',
  `end_date` date NULL COMMENT '年报填写年份，如2007，月报填写具体月份如200808，季报填写年度+季度,如20081',
  `gateway_bgn_date` datetime NULL COMMENT '采用的开始抄表日期',
  `gateway_end_date` datetime NULL COMMENT '采用的截至抄表日期',
  `auto_stat_flag` varchar(8) NULL COMMENT '分为自动和人工，可自行扩充',
  `emp_no` varchar(32) NULL COMMENT '线损报表统计人代码',
  `stat_date` datetime NULL COMMENT '线损报表统计时间',
  `verifier_no` varchar(32) NULL COMMENT '线损报表审核人代码',
  `veri_date` datetime NULL COMMENT '线损报表审核时间',
  `data_status` varchar(8) NULL COMMENT '标识该统计数据的状态,如已统计、已审核、统计异常、统计出错等，可根据需要自行设定',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_ll_stat_byvolt` (
  `id` bigint(20) NOT NULL COMMENT '分压线损统计数据标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `chkunit_id` bigint(20) NULL,
  `volt_code` varchar(32) NULL COMMENT '电压等级',
  `l_ppq` bigint(20) NULL COMMENT '∑线路考核单元供电量',
  `l_spq` bigint(20) NULL COMMENT '∑公变台区考核单元供电量+∑专变台区供电量（没有考核表默认',
  `l_ll_pq` bigint(20) NULL COMMENT '供电量-售电量',
  `tp_llr` double(20,6) NULL COMMENT '本月线损率:线损电量／供电量×100%',
  `llr_plan` double(20,6) NULL COMMENT '计划线损率:计划线损率',
  `l_period_llr` double(20,6) NULL COMMENT '有损同期线损率:当月的往年同期线损率',
  `l_lm_llr` double(20,6) NULL COMMENT '有损上月线损率:有损上月线损率',
  `accu_llr_season` double(20,6) NULL COMMENT '季度累计线损率:季度累计线损电量/季度累计供电量×100%',
  `annual_accu_llr` double(20,6) NULL COMMENT '年累计线损率:年累计线损电量/年累计供电量×100%',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `adj_ppq` bigint(20) NULL COMMENT '调整供电量',
  `adj_spq` bigint(20) NULL COMMENT '调整售电量',
  `ppq` bigint(20) NULL COMMENT '供电量',
  `spq` bigint(20) NULL COMMENT '售电量',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_llr_cmpl` (
  `id` bigint(20) NOT NULL COMMENT '线路线损率完成情况标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `line_no` varchar(16) NULL COMMENT '每条线路在系统中的编码号',
  `line_name` varchar(256) NULL COMMENT '每条线路的名称',
  `read_ppq` bigint(20) NULL COMMENT '该条线路抄见的本期示数-上期示数得到的电量',
  `adj_ppq` bigint(20) NULL COMMENT '根据实际情况手工调整的供电量',
  `t_ppq` bigint(20) NULL COMMENT '抄见供电量+调整供电量',
  `settle_spq` bigint(20) NULL COMMENT '线路用电客户售电量',
  `adj_sale_pq` bigint(20) NULL COMMENT '根据实际情况手工调整的售电量',
  `t_spq` bigint(20) NULL COMMENT '结算售电量+调整售电量',
  `lpq` bigint(20) NULL COMMENT '合计供电量-合计售电量',
  `l_llr` double(20,6) NULL COMMENT '有损线损率:（损失电量/合计供电量）*100%',
  `ll_idx` double(20,6) NULL COMMENT '线损指标:管理部门下发的线损率考核值',
  `idx_diff` double(20,6) NULL COMMENT '指标比差异:线损率-线损率指标',
  `l_period_llr` double(20,6) NULL COMMENT '有损同期线损率:当月的往年同期线损率',
  `period_diff` double(20,6) NULL COMMENT '同比差异:当月线损率-同期线损率年累计线损率=全年线损电量/全年供电量',
  `l_lm_llr` double(20,6) NULL COMMENT '有损上月线损率:有损上月线损率',
  `chain_diff` double(20,6) NULL COMMENT '环比差异:当月线损率-上月线损率年',
  `annual_accu_llr` double(20,6) NULL COMMENT '年累计线损率:年累计线损电量/年累计供电量×100%',
  `accu_period_llr` double(20,6) NULL COMMENT '同期累计线损率:同期累计线损率',
  `accu_period_diff` double(20,6) NULL COMMENT '累计同比差异:累计同比差异',
  `fore_flag` varchar(8) NULL COMMENT '标识是否预估的线损率数据',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `chkunit_org_no` varchar(32) NULL COMMENT '考核单元单位',
  `resp_emp_no` varchar(32) NULL COMMENT '责任人',
  `line_num` int(11) NULL COMMENT '线路个数',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_llr_cmpl_busbar` (
  `id` bigint(20) NOT NULL COMMENT '母线线损率完成情况标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `line_id` bigint(20) NULL COMMENT '母线的系统内部唯一标识',
  `line_no` varchar(16) NULL COMMENT '每条母线在系统中的编码号',
  `line_name` varchar(256) NULL COMMENT '每条母线的名称',
  `read_ppq` bigint(20) NULL COMMENT '该条母线抄见的本期示数-上期示数得到的电量',
  `adj_ppq` bigint(20) NULL COMMENT '根据实际情况手工调整的供电量',
  `t_ppq` bigint(20) NULL COMMENT '抄见供电量+调整供电量',
  `settle_spq` bigint(20) NULL COMMENT '母线用电客户售电量',
  `adj_sale_pq` bigint(20) NULL COMMENT '根据实际情况手工调整的售电量',
  `t_spq` bigint(20) NULL COMMENT '结算售电量+调整售电量',
  `lpq` bigint(20) NULL COMMENT '合计供电量-合计售电量',
  `l_llr` double(20,6) NULL COMMENT '有损线损率:（损失电量/合计供电量）*100%',
  `ll_idx` double(20,6) NULL COMMENT '线损指标:管理部门下发的线损率考核值',
  `idx_diff` double(20,6) NULL COMMENT '指标比差异:线损率-线损率指标',
  `l_period_llr` double(20,6) NULL COMMENT '有损同期线损率:当月的往年同期线损率',
  `period_diff` double(20,6) NULL COMMENT '同比差异:当月线损率-同期线损率年累计线损率=全年线损电量/全年供电量',
  `l_lm_llr` double(20,6) NULL COMMENT '有损上月线损率:有损上月线损率',
  `chain_diff` double(20,6) NULL COMMENT '环比差异:当月线损率-上月线损率年',
  `annual_accu_llr` double(20,6) NULL COMMENT '年累计线损率:年累计线损电量/年累计供电量×100%',
  `accu_period_llr` double(20,6) NULL COMMENT '同期累计线损率:同期累计线损率',
  `accu_period_diff` double(20,6) NULL COMMENT '累计同比差异:累计同比差异',
  `fore_flag` varchar(8) NULL COMMENT '标识是否预估的线损率数据',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `chkunit_org_no` varchar(32) NULL COMMENT '考核单元单位',
  `resp_emp_no` varchar(32) NULL COMMENT '责任人',
  `line_num` int(11) NULL COMMENT '母线个数',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_llr_cmpl_device` (
  `id` bigint(20) NOT NULL COMMENT '母线线损率完成情况标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `device_id` bigint(20) NULL COMMENT '变电站的系统内部唯一标识',
  `device_no` varchar(16) NULL COMMENT '每条变电站在系统中的编码号',
  `device_name` varchar(256) NULL COMMENT '每条变电站的名称',
  `read_ppq` bigint(20) NULL COMMENT '该条母线抄见的本期示数-上期示数得到的电量',
  `adj_ppq` bigint(20) NULL COMMENT '根据实际情况手工调整的供电量',
  `t_ppq` bigint(20) NULL COMMENT '抄见供电量+调整供电量',
  `settle_spq` bigint(20) NULL COMMENT '母线用电客户售电量',
  `adj_sale_pq` bigint(20) NULL COMMENT '根据实际情况手工调整的售电量',
  `t_spq` bigint(20) NULL COMMENT '结算售电量+调整售电量',
  `lpq` bigint(20) NULL COMMENT '合计供电量-合计售电量',
  `l_llr` double(20,6) NULL COMMENT '有损线损率:（损失电量/合计供电量）*100%',
  `ll_idx` double(20,6) NULL COMMENT '线损指标:管理部门下发的线损率考核值',
  `idx_diff` double(20,6) NULL COMMENT '指标比差异:线损率-线损率指标',
  `l_period_llr` double(20,6) NULL COMMENT '有损同期线损率:当月的往年同期线损率',
  `period_diff` double(20,6) NULL COMMENT '同比差异:当月线损率-同期线损率年累计线损率=全年线损电量/全年供电量',
  `l_lm_llr` double(20,6) NULL COMMENT '有损上月线损率:有损上月线损率',
  `chain_diff` double(20,6) NULL COMMENT '环比差异:当月线损率-上月线损率年',
  `annual_accu_llr` double(20,6) NULL COMMENT '年累计线损率:年累计线损电量/年累计供电量×100%',
  `accu_period_llr` double(20,6) NULL COMMENT '同期累计线损率:同期累计线损率',
  `accu_period_diff` double(20,6) NULL COMMENT '累计同比差异:累计同比差异',
  `fore_flag` varchar(8) NULL COMMENT '标识是否预估的线损率数据',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `chkunit_org_no` varchar(32) NULL COMMENT '考核单元单位',
  `resp_emp_no` varchar(32) NULL COMMENT '责任人',
  `line_num` int(11) NULL COMMENT '母线个数',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_llr_cmpl_highvolt` (
  `id` bigint(20) NOT NULL COMMENT '35KV及高压线路线损率完成情况标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `line_id` bigint(20) NULL COMMENT '35KV及高压线路的系统内部唯一标识',
  `line_no` varchar(16) NULL COMMENT '每条35KV及高压线路在系统中的编码号',
  `line_name` varchar(256) NULL COMMENT '每条35KV及高压线路的名称',
  `read_ppq` bigint(20) NULL COMMENT '该条35KV及高压线路抄见的本期示数-上期示数得到的电量',
  `adj_ppq` bigint(20) NULL COMMENT '根据实际情况手工调整的供电量',
  `t_ppq` bigint(20) NULL COMMENT '抄见供电量+调整供电量',
  `settle_spq` bigint(20) NULL COMMENT '35KV及高压线路用电客户售电量',
  `adj_sale_pq` bigint(20) NULL COMMENT '根据实际情况手工调整的售电量',
  `t_spq` bigint(20) NULL COMMENT '结算售电量+调整售电量',
  `lpq` bigint(20) NULL COMMENT '合计供电量-合计售电量',
  `l_llr` double(20,6) NULL COMMENT '有损线损率:（损失电量/合计供电量）*100%',
  `ll_idx` double(20,6) NULL COMMENT '线损指标:管理部门下发的线损率考核值',
  `idx_diff` double(20,6) NULL COMMENT '指标比差异:线损率-线损率指标',
  `l_period_llr` double(20,6) NULL COMMENT '有损同期线损率:当月的往年同期线损率',
  `period_diff` double(20,6) NULL COMMENT '同比差异:当月线损率-同期线损率年累计线损率=全年线损电量/全年供电量',
  `l_lm_llr` double(20,6) NULL COMMENT '有损上月线损率:有损上月线损率',
  `chain_diff` double(20,6) NULL COMMENT '环比差异:当月线损率-上月线损率年',
  `annual_accu_llr` double(20,6) NULL COMMENT '年累计线损率:年累计线损电量/年累计供电量×100%',
  `accu_period_llr` double(20,6) NULL COMMENT '同期累计线损率:同期累计线损率',
  `accu_period_diff` double(20,6) NULL COMMENT '累计同比差异:累计同比差异',
  `fore_flag` varchar(8) NULL COMMENT '标识是否预估的线损率数据',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `chkunit_org_no` varchar(32) NULL COMMENT '考核单元单位',
  `resp_emp_no` varchar(32) NULL COMMENT '责任人',
  `line_num` int(11) NULL COMMENT '35KV及高压线路个数',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_llr_cmpl_subs` (
  `id` bigint(20) NOT NULL COMMENT '变电站线损率完成情况标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `subs_id` bigint(20) NULL COMMENT '变电站的系统内部唯一标识',
  `subs_no` varchar(16) NULL COMMENT '每条变电站在系统中的编码号',
  `subs_name` varchar(256) NULL COMMENT '每条变电站的名称',
  `read_ppq` bigint(20) NULL COMMENT '该条变电站抄见的本期示数-上期示数得到的电量',
  `adj_ppq` bigint(20) NULL COMMENT '根据实际情况手工调整的供电量',
  `t_ppq` bigint(20) NULL COMMENT '抄见供电量+调整供电量',
  `settle_spq` bigint(20) NULL COMMENT '变电站用电客户售电量',
  `adj_sale_pq` bigint(20) NULL COMMENT '根据实际情况手工调整的售电量',
  `t_spq` bigint(20) NULL COMMENT '结算售电量+调整售电量',
  `lpq` bigint(20) NULL COMMENT '合计供电量-合计售电量',
  `l_llr` double(20,6) NULL COMMENT '有损线损率:（损失电量/合计供电量）*100%',
  `ll_idx` double(20,6) NULL COMMENT '线损指标:管理部门下发的线损率考核值',
  `idx_diff` double(20,6) NULL COMMENT '指标比差异:线损率-线损率指标',
  `l_period_llr` double(20,6) NULL COMMENT '有损同期线损率:当月的往年同期线损率',
  `period_diff` double(20,6) NULL COMMENT '同比差异:当月线损率-同期线损率年累计线损率=全年线损电量/全年供电量',
  `l_lm_llr` double(20,6) NULL COMMENT '有损上月线损率:有损上月线损率',
  `chain_diff` double(20,6) NULL COMMENT '环比差异:当月线损率-上月线损率年',
  `annual_accu_llr` double(20,6) NULL COMMENT '年累计线损率:年累计线损电量/年累计供电量×100%',
  `accu_period_llr` double(20,6) NULL COMMENT '同期累计线损率:同期累计线损率',
  `accu_period_diff` double(20,6) NULL COMMENT '累计同比差异:累计同比差异',
  `fore_flag` varchar(8) NULL COMMENT '标识是否预估的线损率数据',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `chkunit_org_no` varchar(32) NULL COMMENT '考核单元单位',
  `resp_emp_no` varchar(32) NULL COMMENT '责任人',
  `line_num` int(11) NULL COMMENT '变电站个数',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_pq_adj` (
  `id` bigint(20) NOT NULL COMMENT '供售电量调整标识',
  `chkunit_id` bigint(20) NULL COMMENT '考核单元标识',
  `app_no` varchar(16) NULL COMMENT '供售电量调整流程实例的唯一标识',
  `adj_ym` varchar(6) NULL COMMENT '描述调整电量到某一个月份',
  `accu_adj_time` datetime NULL COMMENT '负荷调整累计时间,由生产部门提供',
  `adj_code` varchar(8) NULL COMMENT '标识是调整供电量或售电量',
  `io_flag` varchar(8) NULL COMMENT '调入还是调出',
  `adj_pq` bigint(20) NULL COMMENT '调整电量',
  `reason` varchar(256) NULL COMMENT '调整原因的说明',
  `effect_flag` varchar(8) NULL COMMENT '标识供售电量调整记录方案是否已经审批通过，审批后生效',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_subs` (
  `id` bigint(20) NOT NULL COMMENT '变电站系统内部标识',
  `subs_name` varchar(256) NULL COMMENT '变电站名称',
  `subs_no` varchar(16) NULL COMMENT '变电站编号',
  `volt_code` varchar(8) NULL COMMENT '变电站电压等级，引用生产标准代码',
  `subs_addr` varchar(256) NULL COMMENT '变电站地址',
  `mt_num` int(11) NULL COMMENT '主变台数',
  `mt_cap` int(11) NULL COMMENT '主变容量',
  `org_no` varchar(32) NULL COMMENT '变电站管理单位',
  `inline_id` varchar(32) NULL COMMENT '变电站入线的标识',
  `chg_date` datetime NULL COMMENT '变点站最新的变更时间',
  `run_status_code` varchar(8) NULL COMMENT '标识变电站当前状态：运行、停用、拆除。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_subs_line_rela` (
  `id` bigint(20) NOT NULL COMMENT '变电站线路关系标识',
  `subs_id` bigint(20) NULL COMMENT '变电站系统内部标识',
  `line_id` bigint(20) NULL COMMENT '线路的系统内部唯一标识',
  `rela_flag` varchar(8) NULL COMMENT '标志当前生效的变电站线路关系',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_tg` (
  `id` bigint(20) NOT NULL COMMENT '台区标识',
  `org_no` varchar(32) NULL COMMENT '管理单位编号',
  `tg_no` varchar(16) NULL COMMENT '台区编码',
  `tg_name` varchar(256) NULL COMMENT '台区名称',
  `tg_cap` double(16,6) NULL COMMENT '容量:台区容量,为可并列运行的变压器容量之和',
  `inst_addr` varchar(256) NULL COMMENT '安装地址',
  `chg_date` datetime NULL COMMENT '台区新装、拆除、变更的时间',
  `pub_priv_flag` varchar(8) NULL COMMENT '台区是0.公变或者1.专变',
  `run_status_code` varchar(8) NULL COMMENT '台区运行状态',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `extend_id` varchar(32) NULL COMMENT '扩展标识',
  `remark` varchar(4000) NULL COMMENT '备注:可以维护供电区域等备注信息',
  `pf` double(10,6) NULL COMMENT '固定力率：值在0-1之间',
  `rural_cons_code` varchar(8) NULL COMMENT '城农网标志',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_tg_ll_det` (
  `id` bigint(20) NOT NULL COMMENT '台区线损率明细数据标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `tg_no` varchar(16) NULL COMMENT '台区编码',
  `pub_priv_flag` varchar(8) NULL COMMENT '公变/专变',
  `tg_name` varchar(256) NULL COMMENT '台区名称',
  `mr_plan_date` datetime NULL COMMENT '抄表例日',
  `read_ppq` bigint(20) NULL COMMENT '该条线路抄见的本期示数-上期示数得到的电量',
  `adj_ppq` bigint(20) NULL COMMENT '根据实际情况手工调整的供电量',
  `t_ppq` bigint(20) NULL COMMENT '抄见供电量+调整供电量',
  `settle_spq` bigint(20) NULL COMMENT '线路用电客户售电量',
  `adj_sale_pq` bigint(20) NULL COMMENT '根据实际情况手工调整的售电量',
  `t_spq` bigint(20) NULL COMMENT '结算售电量+调整售电量',
  `lpq` bigint(20) NULL COMMENT '合计供电量-合计售电量',
  `l_llr` double(20,6) NULL COMMENT '有损线损率:（损失电量/合计供电量）*100%',
  `ll_idx` double(20,6) NULL COMMENT '线损指标:管理部门下发的线损率考核值',
  `idx_diff` double(20,6) NULL COMMENT '指标比差异:线损率-线损率指标',
  `l_period_llr` double(20,6) NULL COMMENT '有损同期线损率:当月的往年同期线损率',
  `period_diff` double(20,6) NULL COMMENT '同比差异:当月线损率-同期线损率年累计线损率=全年线损电量/全年供电量',
  `l_lm_llr` double(20,6) NULL COMMENT '有损上月线损率:有损上月线损率',
  `chain_diff` double(20,6) NULL COMMENT '环比差异:当月线损率-上月线损率年',
  `annual_accu_llr` double(20,6) NULL COMMENT '年累计线损率:年累计线损电量/年累计供电量×100%',
  `accu_period_llr` double(20,6) NULL COMMENT '同期累计线损率:同期累计线损率',
  `accu_period_diff` double(20,6) NULL COMMENT '累计同比差异:累计同比差异',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `chkunit_org_no` varchar(32) NULL COMMENT '考核单元单位',
  `resp_emp_no` varchar(32) NULL COMMENT '责任人',
  `link_flag` varchar(8) NULL COMMENT '组合标志:组合标志（是、否）',
  `pf` double(20,6) NULL COMMENT '功率因素',
  `rp_pq` bigint(20) NULL COMMENT '无功电量',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号:抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `line_id` bigint(20) NULL COMMENT '线路标识',
  `tg_num` mediumint(9) NULL COMMENT '公变台数',
  `tran_num` mediumint(9) NULL COMMENT '变压器个数',
  `tg_cap` double(20,6) NULL COMMENT '容量:台区容量,为可并列运行的变压器容量之和',
  `total_user_num` mediumint(9) NULL COMMENT '总户数:台区下计费户的退补电量合计',
  `rs_pq` bigint(20) NULL COMMENT '退补电量:台区下计费户的退补电量合计',
  `zero_user_num` mediumint(9) NULL COMMENT '零度用户数:台区下计费户发行电量为0的个数',
  `bulk_ppq` bigint(20) NULL COMMENT '趸购供电量',
  `bulk_spq` bigint(20) NULL COMMENT '趸购售电量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_tg_pq` (
  `id` bigint(20) NOT NULL COMMENT '台区电量标识',
  `stat_id` bigint(20) NULL COMMENT '报表统计记录的标识',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `ppq` bigint(20) NULL COMMENT '台区供电量',
  `tg_spq` bigint(20) NULL COMMENT '台区售电量',
  `pub_priv_flag` varchar(8) NULL COMMENT '公专变标志',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `line_id` bigint(20) NULL COMMENT '线路对应的唯一标识',
  `ym` varchar(6) NULL COMMENT '电费年月',
  `h_ppq` bigint(20) NULL COMMENT '高压侧供电量',
  `total_user_num` mediumint(9) NULL COMMENT '总户数:台区下计费户的档案的总个数',
  `rs_pq` bigint(20) NULL COMMENT '退补电量:台区下计费户的退补电量合计',
  `zero_user_num` mediumint(9) NULL COMMENT '零度用户数:台区下计费户发行电量为0的个数',
  `rp_pq` bigint(20) NULL COMMENT '无功电量',
  `pf` double(10,6) NULL COMMENT '功率因素',
  `ppq_mr_plan_no` varchar(32) NULL COMMENT '线损抄表计划编号',
  `all_user_num` mediumint(9) NULL COMMENT '总户数:台区下计费户的退补电量合计',
  `rs_spq` bigint(20) NULL COMMENT '退补电量:台区下计费户的退补电量合计',
  `zeropq_user_num` mediumint(9) NULL COMMENT '零度用户数:台区下计费户发行电量为0的个数',
  `org_no` varchar(16) NULL COMMENT '单位编号',
  `use_pq_all` int(16) NULL COMMENT '总用电量:部分网省用电量与售电量的概念不同',
  `H_PPQ_MR_PLAN_NO` varchar(32) NULL COMMENT '高压侧线损抄表计划编号',
  `use_pq1` int(16) NULL COMMENT '用电量1',
  `use_pq2` int(16) NULL COMMENT '用电量2',
  `use_pq3` int(16) NULL COMMENT '用电量3',
  `use_pq4` bigint(16) NULL COMMENT '用电量4:可用于存放计费的变损电量等，以方便计算抄见线损率',
  `use_pq5` bigint(16) NULL COMMENT '用电量5:可用于存放计费的线损电量等，以方便计算抄见线损率',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_g_tran` (
  `id` bigint(20) NOT NULL COMMENT '设备的唯一标识，变更的时候用于对应线损模型中的变压器唯一标识',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `org_no` varchar(32) NULL COMMENT '变压器管理单位',
  `cons_id` bigint(20) NULL COMMENT '用电客户的内部唯一标识',
  `type_code` varchar(8) NULL COMMENT '区分是变压器还是高压电动机
                        01 变压器，02 高压电动机',
  `chg_remark` varchar(8) NULL COMMENT '设备的变更说明
                        01 新装、02 停用、03 启用、04 拆除，05 减容，06 减容恢复',
  `tran_name` varchar(256) NULL COMMENT '设备的名称',
  `inst_addr` varchar(256) NULL COMMENT '安装地址',
  `inst_date` datetime NULL COMMENT '设备的安装日期',
  `plate_cap` double(16,6) NULL COMMENT '铭牌容量:设备铭牌上登记的容量',
  `frst_run_date` datetime NULL COMMENT '设备首次运行的日期',
  `actual_start_date` datetime NULL COMMENT '设备的本次业务实际的启用日期',
  `actual_stop_use_date` datetime NULL COMMENT '设备的本次业务实际的停用日期',
  `plan_resume_date` date NULL COMMENT '设备申请的计划恢复日期，如暂停或临时减容业务时，指本条设备的计划恢复的日期',
  `ms_flag` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.17电源用途分类与代码',
  `run_status_code` varchar(8) NULL COMMENT '本次变更前的运行状态
                        01 运行、02  停用、03 拆除',
  `pub_priv_flag` varchar(8) NULL COMMENT '台区是0.公变或者1.专变',
  `chg_cap` double(16,6) NULL COMMENT '变动容量:针对以下情况设计
                        减容期满后的用户以及新装、增容用户，二年内不得申办减容或暂停。如确需继续办理减容或暂停的，减少或暂停部分容量的基本电费应按百分之五十计算收取
                        本属性存储应减少收取的容量，即实际收取的容量等于铭牌容量减去变动容量',
  `due_date` datetime NULL COMMENT '针对以下情况设计
                        减容期满后的用户以及新装、增容用户，二年内不得申办减容或暂停。如确需继续办理减容或暂停的，减少或暂停部分容量的基本电费应按百分之五十计算收取
                        本属性记录继续减容或暂停到期日期，到期日期后变动容量则不生效了，仍按铭牌容量收取基本电费。',
  `protect_mode` varchar(8) NULL COMMENT '受电设备的保护方式，引用代码“变压器保护方式分类”',
  `ground_flag` varchar(8) NULL COMMENT '低压中性点是否接地',
  `frstside_volt_code` varchar(8) NULL COMMENT '设备的一侧电压',
  `sndside_volt_code` varchar(8) NULL COMMENT '设备的二侧电压',
  `model_no` varchar(32) NULL COMMENT '设备的型号',
  `k_value` double(12,4) NULL COMMENT 'K值:K值',
  `factory_name` varchar(256) NULL COMMENT '设备生产厂家名称',
  `made_no` varchar(32) NULL COMMENT '设备的出厂编号',
  `made_date` datetime NULL COMMENT '变压器出厂日期',
  `wire_group_code` varchar(32) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.42变压器接线组别分类与代码
                        01	Yyn0
                        02	Yz11
                        03	Yd11
                        04	Dyn11
                        05	Ynd11
                        06	Ynyn0d11
                        07	Ynyn0yn0
                        08	Yna0d11
                        09	Yna0yn0
                        10	Yd11yn0',
  `cool_mode` varchar(32) NULL COMMENT '引用 5110.41营销代码标准 第41部分 变压器冷却方式分类与代码
                        01	自然冷却
                        02	风冷
                        03	油浸自冷
                        04	油浸水冷
                        05	强迫油循环水冷
                        06	氢冷
                        99	其它机械',
  `rv_hv` varchar(32) NULL COMMENT '额定电压_高压',
  `rc_hv` varchar(32) NULL COMMENT '额定电流_高压',
  `rv_mv` varchar(32) NULL COMMENT '额定电压_中压',
  `rc_mv` varchar(32) NULL COMMENT '额定电流_中压',
  `rv_lv` varchar(32) NULL COMMENT '额定电压_低压',
  `rc_lv` varchar(32) NULL COMMENT '额定电流_低压',
  `sc_resi` varchar(32) NULL COMMENT '设备的断路阻抗描述',
  `k_current` double(12,4) NULL COMMENT 'K值电流:设备的K值电流(来源于受电设备信息类)',
  `test_date` datetime NULL COMMENT '设备最近一次的试验日期',
  `test_cycle` mediumint(5) NULL COMMENT '设备的试验周期',
  `pr_code` varchar(8) NULL COMMENT '设备的产权说明
                        01 局属、02 用户',
  `main_wiring_mode` varchar(256) NULL COMMENT '电气主接线方式',
  `oil_no` varchar(32) NULL COMMENT '油号',
  `subjoint_grade` varchar(32) NULL COMMENT '分接头档次',
  `subjoint_loc` varchar(256) NULL COMMENT '分接头位置',
  `ground_resi` double(12,4) NULL COMMENT '接地电阻:接地电阻',
  `rp_tl_value` double(12,4) NULL COMMENT '无功变损协议值:用于协议值法计算变损',
  `ap_tl_value` double(12,4) NULL COMMENT '有功变损协议值:用于协议值法计算变损',
  `ts_no` varchar(16) NULL COMMENT '变压器变损参数标识',
  `tran_type` varchar(8) NULL,
  `ts_alg_flag` varchar(8) NULL COMMENT '引用 5110.30 营销代码标准 第30部分 变损计算方式分类与代码,
                        0	不计算
                        1	按定比
                        2	按定量
                        3	按标准公式
                        4	按标准表',
  `pdbyq_st_id` bigint(20) NULL COMMENT '配电变压器实体ID',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_kb_a_card_classpq` (
  `id` bigint(20) NOT NULL COMMENT '卡表分类电量标识',
  `app_no` varchar(16) NULL COMMENT '申请编号，各业务流程的唯一标识。',
  `cons_no` varchar(16) NULL COMMENT '用户编号',
  `card_no` varchar(16) NULL COMMENT '电卡编号',
  `meter_id` bigint(20) NULL COMMENT '电能表标识',
  `category` varchar(8) NULL COMMENT '调整类别',
  `effect_type` varchar(8) NULL COMMENT '生效类型。  暂时不用，01-写卡并进入余额；02-仅写卡；03-仅进入余额',
  `adjustment_pq` bigint(20) NULL COMMENT '调整电量(最新一次的调整值)',
  `adjustment_amt` double(18,2) NULL COMMENT '调整金额(最新一次的调整值)用于多功能复费率表写卡为金额的卡表',
  `enter_date` date NULL COMMENT '录入调整电量的日期',
  `opr_id` bigint(20) NULL COMMENT '操作流水号:购电记录的主键标识，代表那笔购电记录使用了调整。',
  `deal_flag` varchar(8) NULL COMMENT '01 未处理，02已处理',
  `enter_no` varchar(32) NULL COMMENT '录入人员',
  `org_no` varchar(32) NULL COMMENT '供电单位',
  `remarks` varchar(4000) NULL COMMENT '产生调整电量的原因',
  `give_cons_no` varchar(16) NULL COMMENT '由A_KBFLDL归档过来,用户编号为被转赠户,转赠户号为被消户号)',
  `give_asset_no` varchar(16) NULL COMMENT '由A_KBFLDL归档过来,转赠资产号为被消户的资产号)',
  `sys_flag` varchar(8) NULL COMMENT '0非系统标志,1系统标识',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  `deal_time` datetime NULL COMMENT '处理时间',
  `cont_fee_id` bigint(20) NULL COMMENT '优惠电量唯一标识',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_p_code` (
  `id` varchar(32) NOT NULL COMMENT '代码标识:本实体记录的唯一标识。',
  `code_sort_id` varchar(32) NOT NULL COMMENT '代码分类标识:本实体记录的唯一标识。',
  `p_code` varchar(32) NULL COMMENT '上级代码:上级代码的代码标识，用于支持多级代码',
  `code_type` varchar(30) NULL COMMENT '代码分类:上级代码分类的代码分类标识',
  `org_no` varchar(32) NULL COMMENT '所属供电单位编号:代码所属单位。',
  `value` varchar(68) NULL COMMENT '代码值:代码值。',
  `name` varchar(256) NULL COMMENT '代码名称:代码值的名称',
  `disp_sn` varchar(8) NULL COMMENT '显示序号:代码显示顺序号。',
  `content1` varchar(312) NULL COMMENT '代码内容1:代码的内容，备用属性',
  `content2` varchar(168) NULL COMMENT '代码内容2:代码的内容',
  `content3` varchar(100) NULL COMMENT '代码内容3:代码的内容',
  `content4` varchar(100) NULL COMMENT '代码内容4:代码的内容',
  `content5` varchar(500) NULL COMMENT '代码内容5:代码的内容',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `take_effect_flag` int(11) NULL COMMENT '生效标识 1生效 0未生效',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_p_code_sort` (
  `id` varchar(32) NOT NULL COMMENT '代码分类标识:本实体记录的唯一标识。',
  `name` varchar(62) NULL COMMENT '代码分类名称:代码分类名称',
  `maint_type_code` varchar(10) NULL COMMENT '维护类型:代码分类的维护类型，用于控制代码的统一性，01 不可维护、02 只可增加、03 可增删改。例如，一个代码是二级代码，省公司要求一级代码必须全省统一，二级代码可以进行增加。',
  `maint_org_no` varchar(32) NULL COMMENT '代码分类维护单位:代码的维护单位，满足代码分级维护管理。',
  `vn` varchar(10) NULL COMMENT '代码版本:代码版本，按照V1.0.1设置',
  `code_type` varchar(30) NULL COMMENT '代码分类:上级代码分类的代码分类标识',
  `valid_flag` int(11) NULL COMMENT '有效标志:是否有效,0否，1是',
  `effect_date` datetime NULL COMMENT '生效时间:代码生效日期',
  `create_user` varchar(32) NULL,
  `create_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_p_special_cp_log` (
  `id` bigint(20) NOT NULL COMMENT '日志标识:本实体记录的唯一标识。',
  `chg_type_code` varchar(8) NULL COMMENT '变更类型:特殊维护的变更类型：新增/修改/删除',
  `table_name` varchar(100) NULL COMMENT '表名称:被维护的表名称',
  `primary_key` varchar(32) NULL COMMENT '主键:表的主键值',
  `log_time` timestamp NOT NULL COMMENT '日志发生时间:日志发生的开始时间',
  `end_time` timestamp NOT NULL COMMENT '更新时间',
  `org_value` varchar(4000) NULL COMMENT '原始值:如果维护类型是“修改”，则表示字段原始值。',
  `cur_value` varchar(4000) NULL COMMENT '当前值:如果维护类型是“修改”，则表示字段新值。',
  `user_name` varchar(32) NULL COMMENT '系统用户名:维护人员的系统用户名',
  `operate` varchar(255) NULL COMMENT '操作说明',
  `login_ip` varchar(32) NULL COMMENT '系统用户ip地址:用户登录的ip地址。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_p_syspara` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识。',
  `para_sort_id` bigint(20) NULL COMMENT '参数分类标识:本实体记录的唯一标识',
  `name` varchar(256) NULL COMMENT '参数名称',
  `para_code` varchar(256) NULL COMMENT '参数编码',
  `type_code` varchar(8) NULL COMMENT '参数值类型：01 数字型、02 字符型、03 日期型',
  `default_value` varchar(350) NULL COMMENT '参数默认值',
  `max_limit` varchar(32) NULL COMMENT '参数值上限，用于参数值校验',
  `min_limit` varchar(32) NULL COMMENT '参数值下限，用于参数值校验',
  `org_no` varchar(32) NULL COMMENT '参数值的单位，如：kWH、元',
  `maint_org_no` varchar(32) NULL COMMENT '参数值的维护单位',
  `effective_flag` varchar(8) NULL COMMENT '参数有效标志',
  `set_time` datetime NULL COMMENT '参数设置时间',
  `effect_time` datetime NULL COMMENT '参数生效时间',
  `expire_time` datetime NULL COMMENT '参数实效时间',
  `app_no` varchar(16) NULL COMMENT '申请编号，各业务流程的唯一标识。',
  `import_level_code` varchar(8) NULL COMMENT '表示参数的重要等级。',
  `order_no` varchar(8) NULL,
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `unit` varchar(256) NULL COMMENT '参数值的单位，如：kWH、元',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_ps_iccard_info` (
  `id` bigint(20) NOT NULL COMMENT 'IC卡信息主键',
  `orgId` varchar(256) NULL COMMENT '组织机构ID',
  `consmeterId` bigint(20) NULL COMMENT '用户电能表ID',
  `purchaseId` bigint(20) NULL COMMENT '购电记录ID',
  `consCode` char(64) NULL COMMENT '用户编号',
  `meterCode` char(64) NULL COMMENT '电能表编号',
  `iccardCode` char(64) NULL COMMENT 'IC卡号',
  `iccardSequenceNum` char(64) NULL COMMENT 'IC卡序列号',
  `iccardType` char(4) NULL COMMENT 'IC卡类型',
  `iccardStatus` char(4) NULL COMMENT 'IC卡状态',
  `iccardTradeFee` decimal(18,6) NULL COMMENT 'IC卡交易金额',
  `iccardTradeQuantity` decimal(18,6) NULL COMMENT 'IC卡交易电量',
  `iccardPurchaseNum` int(11) NULL COMMENT 'IC卡累计购电次数',
  `meterPurchaseNum` int(11) NULL COMMENT '电能表累计购电次数',
  `writeCardStatus` char(4) NULL COMMENT '写卡状态',
  `returnFee` decimal(18,6) NULL COMMENT '退补金额',
  `factoryFee` decimal(18,6) NULL COMMENT '出厂金额',
  `openFee` decimal(18,6) NULL COMMENT '开户金额',
  `meterFee` decimal(18,6) NULL COMMENT '表计余额',
  `unInsertFee` decimal(18,6) NULL COMMENT 'IC卡未插表金额',
  `operateNum` int(11) NULL COMMENT '操作次数',
  `cpuType` char(4) NULL COMMENT 'CPU卡规范',
  `mediumGuid` varchar(64) NULL COMMENT '介质ID',
  `operatorGuid` varchar(64) NULL COMMENT '判断自管户IC卡是否有效',
  `initPreSellTimes` varchar(64) NULL COMMENT '初始购电次数',
  `calutRate` int(11) NULL COMMENT '倍率',
  `updateTime` timestamp NULL COMMENT '更新时间',
  `made_no_int` bigint(20) NULL COMMENT '出厂编号整数值',
  `meterPurchaseId` bigint(20) NULL COMMENT '购电操作记录ID',
  `fillMeterCode` varchar(16) NULL COMMENT '电能表编号全码',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_ps_meter_purchase` (
  `id` bigint(20) NOT NULL COMMENT '物理表购电操作信息主键',
  `orgId` varchar(256) NULL COMMENT '组织机构ID',
  `iccardCode` char(64) NULL COMMENT 'IC卡号',
  `consCode` char(64) NULL COMMENT '用户编号',
  `consName` varchar(256) NULL COMMENT '用户名称',
  `meterCode` char(64) NULL COMMENT '电能表编号',
  `isRemoteSend` char(4) NULL COMMENT '是否支持电费远程下发',
  `iccardPurchaseNum` int(11) NULL COMMENT 'IC卡购电次数',
  `meterPurchaseNum` int(11) NULL COMMENT '电能表购电次数',
  `remotePurchaseNum` int(11) NULL COMMENT '远程购电次数',
  `dealResult` char(4) NULL COMMENT '处理结果',
  `initPreSellTimes` varchar(64) NULL COMMENT '初始购电次数',
  `updateTime` timestamp NULL COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_ps_purchase` (
  `id` bigint(20) NOT NULL COMMENT '购电记录信息主键',
  `orgId` varchar(256) NULL COMMENT '组织机构ID',
  `iccardCode` char(64) NULL COMMENT 'IC卡号',
  `consCode` char(64) NULL COMMENT '用户编号',
  `consName` varchar(256) NULL COMMENT '用户名称',
  `priceName` varchar(128) NULL COMMENT '电价名称',
  `price` decimal(12,8) NULL COMMENT '电价单价',
  `meterCode` char(64) NULL COMMENT '电能表编号',
  `isRemoteSend` char(4) NULL COMMENT '是否支持电费远程下发',
  `chargeNo` bigint(20) NULL COMMENT '缴费序号',
  `chargeChannel` char(8) NULL COMMENT '收费渠道',
  `payType` char(4) NULL COMMENT '支付方式',
  `rechargeType` char(4) NULL COMMENT '充值类型(CM17)',
  `purchaseQuantity` decimal(18,6) NULL COMMENT '购电电量',
  `iccardPurchaseNum` int(11) NULL COMMENT 'IC卡购电次数',
  `meterPurchaseNum` int(11) NULL COMMENT '电能表购电次数',
  `remotePurchaseNum` int(11) NULL COMMENT '远程购电次数',
  `tradeType` char(4) NULL COMMENT '交易类型',
  `tradeFee` decimal(18,6) NULL COMMENT '交易金额',
  `tradeTime` datetime NULL COMMENT '交易时间',
  `tradeResult` char(4) NULL COMMENT '交易处理结果(PS17:01-写卡成功;02-写卡失败)',
  `isReturn` char(4) NULL COMMENT '是否退补本次交易',
  `returnPurchaselId` bigint(20) NULL COMMENT '退补购电记录ID',
  `iccardFee` decimal(18,6) NULL COMMENT 'IC卡金额',
  `adjustAfterFee` decimal(18,6) NULL COMMENT '调整后金额',
  `adjustBeforeId` bigint(20) NULL COMMENT '调整前购电记录ID',
  `primevalId` bigint(20) NULL COMMENT '原始购电记录ID',
  `isNew` char(4) NULL COMMENT '是否当前最新交易记录(SM15)',
  `chargeManId` varchar(32) NULL COMMENT '收费人',
  `operateType` char(4) NULL COMMENT '操作类型(PS18)',
  `operateNum` int(11) NULL COMMENT '操作次数',
  `returnFee` decimal(18,6) NULL COMMENT '退补金额',
  `mac` char(64) NULL COMMENT '机器码',
  `remarks` varchar(256) NULL COMMENT '备注',
  `saleOutletId` bigint(20) NULL COMMENT '售电营业网点ID',
  `makeCardFlag` varchar(32) NULL COMMENT '购电记录制卡标志(写卡失败，写卡成功，数据迁移用)',
  `transferFee` decimal(18,6) NULL COMMENT '余额划转',
  `updateTime` timestamp NULL COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_coll_obj` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `cp_no` varchar(16) NOT NULL COMMENT '本实体记录的唯一标识',
  `meter_id` bigint(20) NULL COMMENT '本实体记录的唯一标识号，取自营销设备域的电能表信息实体。',
  `coll_port` int(5) NULL COMMENT '采集端口:与电能表接线的端口号。',
  `ct_ratio` varchar(8) NULL COMMENT '电流互感器的变比',
  `pt_ratio` varchar(8) NULL COMMENT '电压互感器的变比',
  `t_factor` double(17,2) NULL COMMENT '综合倍率:综合倍率=CT变比*PT变比',
  `meter_const` varchar(8) NULL COMMENT '表常数:电能表的表常数',
  `port_no` varchar(8) NULL COMMENT '端口号:端口号',
  `pulse_attr` varchar(8) NULL COMMENT '脉冲属性:脉冲属性：1正向、2反向',
  `mp_desc` varchar(256) NULL COMMENT '采集对象描述',
  `obj_type` varchar(8) NULL COMMENT '采集对象类型',
  `wire_mode` varchar(8) NULL COMMENT '接线方式',
  `comm_addr1` varchar(200) NULL COMMENT '通讯地址1',
  `comm_addr2` varchar(200) NULL COMMENT '通讯地址2',
  `comm_prot_no` varchar(8) NULL COMMENT '通讯规约',
  `comm_mode` varchar(8) NULL COMMENT '通讯方式',
  `rev_flag` varchar(8) NULL COMMENT '反向接入标志：1是，0否',
  `read_flag` varchar(8) NULL COMMENT '可抄标志',
  `sette_flag` varchar(8) NULL COMMENT '满足结算标志',
  `sette_date` date NULL COMMENT '结算标志时间',
  `line_485_length` double(12,4) NULL COMMENT '485线长度',
  `ps_no` varchar(32) NULL COMMENT '电源编号',
  `line_in_id` bigint(20) NULL COMMENT '进线线路标识',
  `line_in_name` varchar(256) NULL COMMENT '进线线路名称',
  `line_pulse_length` double(12,4) NULL COMMENT '脉冲线长度',
  `bak_flag` varchar(8) NULL COMMENT '是否备用',
  `collector_id` bigint(20) NULL COMMENT '台区的内部唯一标识',
  `bx_no` varchar(16) NULL COMMENT '表箱编号:表箱编号',
  `add_flag` varchar(8) NULL COMMENT '电量累加标志:该表计电量是否要合并到终端电量中，1 该表电量从终端中扣除2 加到终端中作为计算依据',
  `active_flag` varchar(8) NULL COMMENT '有无功标志：1 有功 2 无功',
  `cons_id` bigint(20) NULL COMMENT '用户标识',
  `mp_id` bigint(20) NULL COMMENT '计量点标识',
  `org_no` varchar(32) NULL COMMENT '供电单位编号:供电管理单位的代码',
  `arc_date` datetime NULL COMMENT '归档日期',
  `carr_freq` varchar(8) NULL COMMENT '载波中心频率',
  `chip_manuf` varchar(8) NULL COMMENT '芯片厂家',
  `meter_close_mode` varchar(8) NULL COMMENT '卡表跳闸方式',
  `baudrate_code` varchar(16) NULL COMMENT '波特率:不同的电能表的波特率是不同的',
  `serial_para` varchar(8) NULL COMMENT '串口参数',
  `measure_point` int(5) NULL COMMENT '测量点号',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  `major` varchar(8) NULL COMMENT '大分类',
  `minor` varchar(8) NULL COMMENT '小分类',
  `rate` int(11) NULL COMMENT '电能表费率个数',
  `commun_psd` varchar(32) NULL COMMENT '通讯密码',
  `index_no` varchar(8) NULL COMMENT '序号',
  `tg_id` bigint(20) NULL COMMENT '台区标识',
  `subs_id` bigint(20) NULL COMMENT '变电站标识',
  `round_num` varchar(8) NULL COMMENT '电能表整数位个数',
  `small_num` varchar(8) NULL COMMENT '小数位个数',
  `switch_status` varchar(8) NULL COMMENT '开关状态',
  `online_status` varchar(8) NULL COMMENT '下发状态',
  `meter_run_status` varchar(8) NULL COMMENT '电能表运行状态',
  `meter_para_id` bigint(20) NULL COMMENT '电表参数模板标识',
  `meter_type` varchar(8) NULL COMMENT '电表类型',
  `ll_flag` varchar(8) NULL COMMENT '线损统计标志',
  `cj_tg_total` varchar(8) NULL COMMENT '是否主表(参与电量计算)',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_coll_obj_scheme` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `design_scheme_id` bigint(20) NULL COMMENT '采集点设计方案标识',
  `obj_id` bigint(20) NULL COMMENT '采集对象标识',
  `meter_id` bigint(20) NULL COMMENT '电能表标识',
  `coll_port` int(5) NULL COMMENT '与电能表接线的端口号',
  `ct_ratio` varchar(8) NULL COMMENT '电流互感器的变比',
  `pt_ratio` varchar(8) NULL COMMENT '电压互感器的变比',
  `tl_factor` double(17,2) NULL COMMENT '综合倍率',
  `meter_const` varchar(8) NULL COMMENT '电能表的表常数',
  `port_no` varchar(8) NULL COMMENT '端口号',
  `pulse_attr` varchar(8) NULL COMMENT '脉冲属性',
  `mp_desc` varchar(256) NULL COMMENT '采集对象描述',
  `obj_type` varchar(20) NULL COMMENT '采集对象类型',
  `wire_mode` varchar(8) NULL COMMENT '接线方式',
  `comm_addr1` varchar(200) NULL COMMENT '通讯地址1',
  `comm_addr2` varchar(200) NULL COMMENT '通讯地址2',
  `comm_prot_no` varchar(8) NULL COMMENT '通讯规约',
  `comm_mode` varchar(8) NULL COMMENT '通讯方式',
  `rev_flag` varchar(8) NULL COMMENT '反向接入标志1是，0否',
  `scheme_src` varchar(8) NULL COMMENT '指明采集对象方案是从其它业务类过来的还是采集业务类本身的。
            01：电能信息采集业务类
            02：取自于其它业务类的计量方案',
  `obj_flag` varchar(8) NULL COMMENT '是否已接到终端
            0：未接入
            1：已接入',
  `mp_id` bigint(20) NULL COMMENT '计量点唯一标识',
  `mp_no` varchar(16) NULL COMMENT '计量点编号',
  `mp_name` varchar(256) NULL COMMENT '计量点名称',
  `mp_addr` varchar(256) NULL COMMENT '计量点地址',
  `mp_cap` double(16,6) NULL COMMENT '计量点容量',
  `type_code` varchar(8) NULL COMMENT '定义计量点的主要分类，包括：01用电客户、02关口等',
  `side_code` varchar(8) NULL COMMENT '标明计量点所属的具体位置，包括：01变电站内、02变电站外、03高压侧、04低压侧等',
  `volt_code` varchar(8) NULL COMMENT '电压等级',
  `cons_id` bigint(20) NULL COMMENT '用户标识',
  `ref_meter_flag` varchar(8) NULL COMMENT '是否参考表:标明电能表是否是参考表，包括01是、02否',
  `bak_flag` varchar(8) NULL COMMENT '是否备用电能表',
  `line_in_id` bigint(20) NULL COMMENT '进线线路的标识',
  `line_in_name` varchar(256) NULL COMMENT '进线线路的名称',
  `line_485_length` double(12,4) NULL COMMENT '485线长度',
  `line_pulse_length` double(12,4) NULL COMMENT '脉冲线长度',
  `ps_no` varchar(32) NULL COMMENT '电源编号',
  `read_flag` varchar(8) NULL COMMENT '抄表情况
            01：远抄
              02：不可抄
             03：不抄表',
  `chg_mode` varchar(8) NULL COMMENT '变更方式:采集对象变更方式：01新装:02换取:03保留:04拆除',
  `collector_id` bigint(20) NULL COMMENT '其它运行设备标识',
  `bx_no` varchar(16) NULL COMMENT '表箱编号',
  `deal_status` varchar(8) NULL COMMENT '处理状态:0-未处理,1-已处理',
  `meter_scheme_id` bigint(20) NULL COMMENT '电能表方案标识',
  `add_flag` varchar(8) NULL COMMENT '电量累加标志:该表计电量是否要合并到终端电量中，1 该表电量从终端中扣除2 加到终端中作为计算依据',
  `active_flag` varchar(8) NULL COMMENT '有无功标志：1 有功 2 无功',
  `carr_freq` varchar(50) NULL COMMENT '载波中心频率',
  `chip_manuf` varchar(8) NULL COMMENT '芯片厂家',
  `meter_close_mode` varchar(8) NULL COMMENT '卡表跳闸方式',
  `baudrate_code` varchar(16) NULL COMMENT '波特率:不同的电能表的波特率是不同的',
  `serial_para` varchar(8) NULL COMMENT '串口参数',
  `measure_point` int(5) NULL COMMENT '测量点号',
  `comm_password` varchar(32) NULL COMMENT '密码',
  `cons_sort_code` varchar(8) NULL COMMENT '用户一种常用的分类方式，方便用户的管理
            01 高压，02 低压非居民，03 低压居民',
  `old_chg_desc` varchar(8) NULL COMMENT '原变更方式:采集对象变更方式：01新装:02换取:03保留:04拆除',
  `create_time` datetime NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` datetime NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人员',
  `major` varchar(8) NULL COMMENT '大分类',
  `minor` varchar(8) NULL COMMENT '小分类',
  `rate` int(11) NULL COMMENT '电能表费率个数',
  `commun_psd` varchar(32) NULL COMMENT '通讯密码',
  `index_no` varchar(8) NULL COMMENT '序号',
  `round_num` varchar(8) NULL COMMENT '电能表整数位个数',
  `small_num` varchar(8) NULL COMMENT '小数位个数',
  `ll_flag` varchar(8) NULL COMMENT '线损统计标志',
  `meter_para_id` bigint(20) NULL COMMENT '电表参数模板标识',
  `meter_type` varchar(8) NULL COMMENT '电表类型',
  `cj_tg_total` varchar(8) NULL COMMENT '是否主表(参与电量计算)',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_cons_balance_day` (
  `id` varchar(32) NOT NULL,
  `region` int(11) NOT NULL COMMENT '集中器逻辑地址',
  `local` int(11) NOT NULL COMMENT '集中器区域码',
  `pn` int(11) NOT NULL COMMENT '采集点',
  `recordTime` varchar(32) NULL COMMENT '数据冻结时间',
  `remainMoney` double NULL COMMENT '剩余金额',
  `createDate` varchar(32) NULL COMMENT '创建时间',
  `buyNum` int(11) NULL COMMENT '购电次数',
  `remainEnergy` double NULL COMMENT '剩余电量',
  `sumEnergy` double NULL COMMENT '总电量',
  `sumMoney` double NULL COMMENT '总金额',
  `overdraftEnergy` double NULL,
  `overdraftLimit` double NULL,
  `alarmEnergy` double NULL,
  `failEnergy` double NULL,
  `settlementDate` varchar(32) NULL COMMENT '结算日期',
  `settlementBuyNum` int(11) NULL COMMENT '结算日当天购电次数',
  `settlementRemainMoney` varchar(255) NULL COMMENT '结算日当天电表余额',
  `dbwb` varchar(255) NULL COMMENT '，取自

SELECT
	sum( CASE category WHEN ''03'' THEN adjustment_amt WHEN ''04'' THEN adjustment_amt END ) ''dbwb'' 
FROM
	m_kb_a_card_classpq 
WHERE 1=1
	AND deal_flag = ''01'' 
	and cons_no = ? 
GROUP BY
	cons_no',
  `moneyCompared` varchar(255) NULL COMMENT '与上一次采集金额相比，是否有变化 1是  0否',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_cp` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `name` varchar(256) NULL COMMENT '具体的采集点名称，当一户一套采集装置时，可以使用户名。',
  `cp_type_code` varchar(8) NULL COMMENT '代码类，包括关口采集点和用户采集点。',
  `status_code` varchar(8) NULL COMMENT '采集点状态：1：初定方案、2：制定方案、3：已勘察、4：已确定终端安装方案',
  `cp_addr` varchar(256) NULL COMMENT '采集点地址',
  `gps_longitude` varchar(32) NULL COMMENT 'GPS经度',
  `gps_latitude` varchar(32) NULL COMMENT 'GPS纬度',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `cp_no` varchar(16) NULL COMMENT '采集点编号',
  `org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `tg_id` bigint(20) NULL COMMENT '台区标识：台区标识 (g_tg.tg_id)',
  `arc_date` datetime NULL COMMENT '归档日期',
  `gps_type` varchar(8) NULL COMMENT '坐标系:01 GPS坐标;02 国标',
  `gps_sourse` varchar(8) NULL COMMENT '坐标数据来源:01 设备采集 02:换取复制',
  `subs_id` bigint(20) NULL COMMENT '变电站唯一标识',
  `tmp_group_id` varchar(32) NULL COMMENT '模板组id',
  `line_id` bigint(20) NULL COMMENT '线路标识',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_cp_comm_para` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `cp_no` varchar(16) NULL COMMENT '本实体记录的唯一标识',
  `terminal_addr` varchar(32) NULL COMMENT '终端通信的地址码信息。',
  `protocol_type_code` varchar(8) NULL COMMENT '规约类型，如04版规约、96版规约',
  `channel_no` varchar(16) NULL COMMENT '230M通信主台的信道编号。',
  `rts_on` mediumint(9) NULL COMMENT '230M通信的RTS时间参数。',
  `rts_off` mediumint(9) NULL COMMENT '230M通信的RTS时间参数。',
  `transmit_delay` mediumint(9) NULL COMMENT '230M通信的传输延时。',
  `resp_timeout` mediumint(9) NULL COMMENT '230M通信的响应超时。',
  `master_ip` varchar(32) NULL COMMENT '网络通信的主用IP地址。',
  `spare_ip_addr` varchar(32) NULL COMMENT '网络通信的备用IP地址。',
  `gateway_ip` varchar(32) NULL COMMENT '网络通信的网关IP地址。',
  `proxy_ip_addr` varchar(32) NULL COMMENT '网络通信的代理IP地址。',
  `master_port` mediumint(9) NULL COMMENT '网络通信的主用端口。',
  `spare_port` mediumint(9) NULL COMMENT '网络通信的备用端口。',
  `gateway_port` mediumint(9) NULL COMMENT '网络通信的网关端口。',
  `proxy_port` mediumint(9) NULL COMMENT '网络通信的代理端口。',
  `gprs_code` varchar(32) NULL COMMENT 'GPRS通信的手机号码。',
  `sms_no` varchar(32) NULL COMMENT 'GPRS通信SMS方式的短信号码。',
  `heartbeat_cycle` mediumint(9) NULL COMMENT 'GPRS通信的心跳周期。',
  `start_date` datetime NULL COMMENT 'GPRS通信的SIM卡或UIM卡启用日期。',
  `alg_no` varchar(16) NULL COMMENT '终端通信的加密算法编号。',
  `alg_key` varchar(32) NULL COMMENT '终端通信的算法密钥。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `area_code` varchar(32) NULL COMMENT '终端区位码',
  `nakwait` smallint(6) NULL COMMENT '终端无回答超时: 单位：毫秒',
  `relaytype` varchar(8) NULL COMMENT '中继类型:01-无中继 02-无线中继 03-终端中继 04-智能中继',
  `tran_terminal_id` varchar(32) NULL COMMENT '经由转发的终端:转发终端的ID标识',
  `gprs_id` varchar(32) NULL COMMENT 'GPRS标识:终端SIM卡的IP地址',
  `rts` int(11) NULL COMMENT 'RTS延时:终端数传机RTS延时（20毫秒）',
  `start_delay` int(11) NULL COMMENT '启动延迟时间:终端作为启动站允许传输延时时间（分）',
  `resend_num` int(11) NULL COMMENT '超时重发次数: 终端等待从动站响应的超时重发次数',
  `group_addr1` varchar(256) NULL COMMENT '群组地址1',
  `group_addr2` varchar(256) NULL COMMENT '群组地址2',
  `group_addr3` varchar(256) NULL COMMENT '群组地址3',
  `group_addr4` varchar(256) NULL COMMENT '群组地址4',
  `group_addr5` varchar(256) NULL COMMENT '群组地址5',
  `group_addr6` varchar(256) NULL COMMENT '群组地址6',
  `group_addr7` varchar(256) NULL COMMENT '群组地址7',
  `group_addr8` varchar(256) NULL COMMENT '群组地址8',
  `st_comm_pass` varchar(32) NULL COMMENT '终端通信密码',
  `master_comm_pass` varchar(32) NULL COMMENT '主站通信密码',
  `st_ip` varchar(32) NULL COMMENT '终端IP',
  `st_port` mediumint(9) NULL COMMENT '终端端口',
  `tel_no` varchar(32) NULL COMMENT '电话号码',
  `meter_reading_count` int(11) NULL COMMENT '连续采集电表数',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_cp_cons_rela` (
  `id` bigint(20) NOT NULL COMMENT '采集用户关系标识：本实体记录的唯一标识',
  `cp_no` varchar(16) NULL COMMENT '采集点编号：本实体记录的唯一标识',
  `cons_id` bigint(20) NULL COMMENT '用户标识：本实体记录的唯一标识，产生规则为流水号',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_cp_mp_rela` (
  `id` bigint(20) NOT NULL COMMENT '采集计量对照标识：本实体记录的唯一标识',
  `cp_no` varchar(16) NULL COMMENT '采集点编号：本实体记录的唯一标识',
  `mp_id` bigint(20) NULL COMMENT '容器所属的计量点唯一标识号',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL,
  `update_user` varchar(32) NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_data` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号，作为应用时标识关联关系。',
  `mr_plan_no` bigint(20) NULL COMMENT '本实体记录外部唯一标识，产生规则为流水号',
  `app_no` varchar(20) NULL,
  `calc_id` bigint(20) NULL COMMENT '对应所算费结果所对应的电费记录',
  `amt_ym` varchar(6) NULL COMMENT '电费年月，此处用于描述抄表年月',
  `cons_no` varchar(16) NULL COMMENT '用户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `meter_id` bigint(20) NULL COMMENT '取自营销设备域的电能表信息实体。',
  `mp_id` bigint(20) NULL COMMENT '计量点编号，引用自计量点实体计量点实体属性',
  `mr_sn` int(11) NULL COMMENT '抄表顺序号，用于方便抄表给计量点的排序号',
  `avg_pq` bigint(20) NULL COMMENT '平均电量:一边为前三个月的平均电量，单位：千瓦时',
  `mr_digit` double(10,6) NULL COMMENT '抄见位数:电能表抄表时的位数，包括01 4.0、02 4.1、03 4.2、04 5.0、05 5.1、06 5.2、07 6.0、08 6.1、09 6.2、10 12.3、11 16.2、12 5.3等',
  `read_type_code` varchar(8) NULL COMMENT '示数类型，引用营销标准代码集5110.75电能表示数类型分类与代码，并包括：
            需量(尖峰)
            需量(峰)
            需量(平)
            需量(谷)',
  `t_factor` double(10,2) NULL COMMENT '综合倍率:综合倍率。',
  `last_mr_num` double(12,4) NULL COMMENT '上次抄见示数:上次抄见示数：用于存放用户本次抄见示数。',
  `last_mr_pq` bigint(20) NULL COMMENT '上次抄见电量:上次抄见电量：用于存放用户上次 计费抄见电量。单位：千瓦时',
  `this_read` double(12,4) NULL COMMENT '本次抄见示数:本次抄见示数。',
  `this_read_pq` bigint(20) NULL COMMENT '本次抄见电量:本次抄见电量。有功表、无功表抄见电量计算：抄见电量i=（本次示数i－上次示数i）× 综合倍率；                                                                                                                                                            
            需量表抄见电量计算：抄见最大需量i= 本次示数i × 综合倍率                                                                                                                                                                                                                                                                                                      
            其中i表示各时段。                                                                                                                                                                                                                                                                                                                                                             
            单位：千瓦时',
  `mr_status_code` varchar(8) NULL COMMENT '抄表状态，已抄、未抄。',
  `excp_type_code` varchar(8) NULL COMMENT '异常抄表类别：计量异常、门闭、违约用电、窃电、翻转、倒转 、倒转且翻转。',
  `last_mr_date` datetime NULL COMMENT '上次抄表日期：用于存放用户上次计费抄表日期。',
  `this_ymd` datetime NULL COMMENT '本次抄表日期。',
  `src_code` varchar(8) NULL COMMENT '抄表数据来源：抄表、变更、退补模拟、示数撤回等，用代码表示。',
  `rela_app_no` varchar(16) NULL COMMENT '业扩变更等旧申请编号。',
  `mr_factor` varchar(8) NULL COMMENT '定义电能表的抄表难度系数值，根据量测域中事先定义的抄表难度标准系数和具体数据计算而来。',
  `actual_mode` varchar(8) NULL COMMENT '实际使用抄表方式：引用国家电网公司营销管理代码类集: 5110.31 电能计量抄表方式/采集方式分',
  `meter_date` datetime NULL COMMENT '电能表对时前日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `ref_meter_flag` varchar(8) NULL COMMENT '是否参考表:标明电能表是否是参考表，包括01是、02否',
  `use_id` bigint(20) NULL COMMENT '用途标识',
  `usage_code` varchar(8) NULL COMMENT '"用途代码:引用国家电网公司营销管理代码类集:5110.19电能计量点类型分类与代码（01售电侧结算、02台区供电考核、03线路供电考核、04指标分析、05趸售供电关口、06',
  `asset_no` varchar(32) NULL COMMENT '资产编号:资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '出厂编号:厂家印制的编号',
  `comm_no` varchar(8) NULL COMMENT '通讯规约:通讯规约：645、…',
  `meas_box` varchar(32) NULL COMMENT '计量箱号',
  `remain_amt` double(18,2) NULL COMMENT '剩余金额:智能表剩余金额',
  `adjust_amt` double(18,2) NULL COMMENT '调整电费:费控表计算出的电费和正常电费计算出的电费的差值电费',
  `adjust_35_pq` bigint(20) NULL COMMENT '35度政策调整电量',
  `calc_35_pq_flag` varchar(8) NULL COMMENT '35度政策计算结果 00 未计算 01 已计算 02 计算失败：采集示数缺失',
  `purchase_times` int(10) NULL COMMENT '表计购电次数',
  `mic_ym` varchar(6) NULL COMMENT '小电量年月',
  `sys_purp_times` int(100) NULL COMMENT '抄表时系统购电次数',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_data_arc` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号，作为应用时标识关联关系。',
  `mr_plan_no` varchar(32) NULL COMMENT '本实体记录外部唯一标识，产生规则为流水号',
  `app_no` varchar(20) NULL,
  `calc_id` bigint(20) NULL COMMENT '对应所算费结果所对应的电费记录',
  `amt_ym` mediumint(6) NOT NULL COMMENT '电费年月，此处用于描述抄表年月',
  `cons_no` varchar(16) NULL COMMENT '用户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `meter_id` bigint(20) NULL COMMENT '取自营销设备域的电能表信息实体。',
  `mp_id` bigint(20) NULL COMMENT '计量点编号，引用自计量点实体计量点实体属性',
  `mr_sn` int(11) NULL COMMENT '抄表顺序号，用于方便抄表给计量点的排序号',
  `avg_pq` bigint(20) NULL COMMENT '平均电量:一边为前三个月的平均电量，单位：千瓦时',
  `mr_digit` double(10,6) NULL,
  `read_type_code` varchar(8) NULL COMMENT '示数类型，引用营销标准代码集5110.75电能表示数类型分类与代码，并包括：
            需量(尖峰)
            需量(峰)
            需量(平)
            需量(谷)',
  `t_factor` double(10,2) NULL,
  `last_mr_num` double(12,4) NULL,
  `last_mr_pq` bigint(20) NULL COMMENT '上次抄见电量:上次抄见电量：用于存放用户上次 计费抄见电量。单位：千瓦时',
  `this_read` double(12,4) NULL,
  `this_read_pq` bigint(20) NULL COMMENT '本次抄见电量:本次抄见电量。有功表、无功表抄见电量计算：抄见电量i=（本次示数i－上次示数i）× 综合倍率；',
  `mr_status_code` varchar(8) NULL COMMENT '抄表状态，已抄、未抄。',
  `excp_type_code` varchar(8) NULL COMMENT '异常抄表类别：计量异常、门闭、违约用电、窃电、翻转、倒转 、倒转且翻转。',
  `last_mr_date` datetime NULL COMMENT '上次抄表日期：用于存放用户上次计费抄表日期。',
  `this_ymd` datetime NULL COMMENT '本次抄表日期。',
  `src_code` varchar(8) NULL COMMENT '抄表数据来源：抄表、变更、退补模拟、示数撤回等，用代码表示。',
  `rela_app_no` varchar(16) NULL COMMENT '业扩变更等旧申请编号。',
  `mr_factor` varchar(8) NULL COMMENT '定义电能表的抄表难度系数值，根据量测域中事先定义的抄表难度标准系数和具体数据计算而来。',
  `actual_mode` varchar(8) NULL COMMENT '实际使用抄表方式：引用国家电网公司营销管理代码类集: 5110.31 电能计量抄表方式/采集方式分',
  `meter_date` datetime NULL COMMENT '电能表对时前日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `ref_meter_flag` varchar(8) NULL COMMENT '是否参考表:标明电能表是否是参考表，包括01是、02否',
  `use_id` bigint(20) NULL COMMENT '用途标识',
  `usage_code` varchar(8) NULL COMMENT '"用途代码:引用国家电网公司营销管理代码类集:5110.19电能计量点类型分类与代码（01售电侧结算、02台区供电考核、03线路供电考核、04指标分析、05趸售供电关口、06',
  `asset_no` varchar(32) NULL COMMENT '资产编号:资产编号，局编号',
  `made_no` varchar(32) NULL COMMENT '出厂编号:厂家印制的编号',
  `comm_no` varchar(8) NULL COMMENT '通讯规约:通讯规约：645、…',
  `meas_box` varchar(32) NULL COMMENT '计量箱号',
  `remain_amt` double NULL COMMENT '剩余金额:智能表剩余金额',
  `adjust_amt` double NULL COMMENT '调整电费:费控表计算出的电费和正常电费计算出的电费的差值电费',
  `adjust_35_pq` bigint(20) NULL COMMENT '35度政策调整电量',
  `calc_35_pq_flag` varchar(8) NULL COMMENT '35度政策计算结果 00 未计算 01 已计算 02 计算失败：采集示数缺失',
  `purchase_times` int(100) NULL COMMENT '表计购电次数',
  `mic_ym` varchar(6) NULL COMMENT '小电量年月',
  `sys_purp_times` int(100) NULL COMMENT '抄表时系统购电次数',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_grid_user` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `effect_flag` varchar(1) NULL COMMENT '生效标志',
  `attendant` varchar(32) NULL COMMENT '网格服务员',
  `attendantcode` varchar(32) NULL COMMENT '网格服务员编码',
  `tel` varchar(32) NULL COMMENT '电话号码',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_maint_app` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `app_no` varchar(32) NULL,
  `org_no` varchar(32) NULL COMMENT '单位',
  `sort_type_cde` varchar(8) NULL COMMENT '维护类别：新建调整注销',
  `maint_date` datetime NULL COMMENT '用于描述属性维护得日期',
  `maintainer_no` varchar(32) NULL COMMENT '用于描述维护人员代码',
  `maint_remark` varchar(256) NULL COMMENT '维护说明，对抄表段维护申请进行说明',
  `flow_flag` int(11) NULL COMMENT '流程生效标识:标准代码，来源于营销管理代码类集5110.41：0 否，1 是',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_maint_app_arc` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `app_no` varchar(32) NULL,
  `org_no` varchar(32) NULL COMMENT '单位',
  `sort_type_cde` varchar(8) NULL COMMENT '维护类别：新建调整注销',
  `maint_date` datetime NULL COMMENT '用于描述属性维护得日期',
  `maintainer_no` varchar(32) NULL COMMENT '用于描述维护人员代码',
  `maint_remark` varchar(256) NULL COMMENT '维护说明，对抄表段维护申请进行说明',
  `flow_flag` int(11) NULL COMMENT '流程生效标识:标准代码，来源于营销管理代码类集5110.41：0 否，1 是',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_oper_activity` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `act_code` varchar(4) NULL COMMENT '抄表的操作环节，用标准代码表示，如：01：数据准备、02：数据下装、03：抄表、04：上装、05：复核等。',
  `operator_no` varchar(32) NULL COMMENT '抄表操作环节负责人的人员代码。',
  `effect_flag` int(11) NULL COMMENT '生效标志',
  `status_date` datetime NULL COMMENT '状态时间',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_plan` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录外部唯一标识，产生规则为流水号',
  `mr_day_id` bigint(20) NULL COMMENT '计划抄表例日ID',
  `app_no` varchar(20) NULL,
  `event_type` varchar(8) NULL COMMENT '抄表事件类型，引用代码“抄表事件类型”，包括：
            001，电费结算抄表
            002，稽查抄表
            003，线损关口抄表
            004，分次结算第1...N-1次抄表
            005，电费结算仿真抄表
            006，漏抄
            007，估抄
            008，业扩变更结算抄表',
  `plan_type_code` varchar(16) NULL COMMENT '抄表计划类型：正常计划、稽查计划、临时计划等。',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `amt_ym` varchar(6) NULL COMMENT '电费年月，此处用于描述抄表年月',
  `reader_no` varchar(32) NULL COMMENT '抄表员工号，抄表员的人员代码',
  `mr_mode_code` varchar(8) NULL COMMENT '抄表方式：引用国家电网公司营销管理代码类集: 5110.31 电能计量抄表方式/采集方式分',
  `last_mr_date` datetime NULL COMMENT '上次抄表日期：用于存放用户上次计费抄表日期。',
  `plan_mr_date` varchar(8) NULL COMMENT '计划抄表日期：规定的抄表日期，抄表例日的实例。',
  `plan_mr_time` datetime NULL COMMENT '计划抄表时间：用于自动化抄表的单个抄表计划中抄表数据定时获取。',
  `mrm_no` varchar(16) NULL COMMENT '抄表机编码，下载抄表数据时记录，防止下一次下载抄表数据时未上传数据被覆盖。',
  `plan_status` varchar(8) NULL COMMENT '当前计划状态，引用代码“抄核状态代码”，包括：
            00，初始化：生成计划时
            01，数据准备：准备数据后
            02，数据下载：抄表机下载后
            03，录入：录入手工抄表数据后
            04，上装：抄表机抄表上装后
            05，复核：复核完成。
            07，电量电费计算
            08，电量电费审核
            09，发行',
  `finish_flag` varchar(1) NULL COMMENT '抄表完成标识：已经获取更新本次抄见示数。',
  `usage_type_code` varchar(8) NULL COMMENT '定义计量点的主要用途，引用国家电网公司营销管理代码类集:5110.19电能计量点类型分类与代码（01售电侧结算、02台区供电考核、03线路供电考核、04指标分析、05趸售供电关口、06地市供电关口、07省级供电关口、08跨省输电关口、09跨区输电关口、10跨国输电关口、11发电上网关口......）',
  `calc_date` datetime NULL COMMENT '电费计算日期',
  `send_date` datetime NULL COMMENT '电费发行日期',
  `actual_date` datetime NULL COMMENT '实际抄表日期',
  `remark` varchar(256) NULL COMMENT '备注',
  `tmp_cons_no` mediumtext NULL COMMENT '产生的临时抄表计划用户编号用逗号分割，数据准备时使用',
  `data_prepare_time` datetime NULL COMMENT '抄表数据准备时间',
  `finish_status` varchar(8) NULL COMMENT '自动准备完成状态：如果该抄表计划用于自动抄表，用于记录自动抄表完成状态：如：数据准备完成、抄表完成，抄表异常等',
  `auto_ready_flag` int(11) NULL COMMENT '是否自动抄表标记，0为否，1为是',
  `step_finish_code` char(8) NULL COMMENT '00：未准备 01：准备失败 02：已抄 03：未抄…',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `plan_flag` varchar(64) NULL COMMENT '描述多个计划同一批次处理以及每个计划完成状态，格式：唯一序列#状态',
  `ope_type` varchar(2) NULL COMMENT '操作类型(空或01数据准备，02档案调整，03另发及销户)',
  `period_code` varchar(8) NULL COMMENT '抄表周期，引用营销代码标准5110.2抄表周期分类与代码，包括：1，每月  2，双月 3，每月多次',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_plan_arc` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录外部唯一标识，产生规则为流水号',
  `mr_day_id` bigint(20) NULL COMMENT '计划抄表例日ID',
  `app_no` varchar(20) NULL,
  `event_type` varchar(8) NULL COMMENT '抄表事件类型，引用代码“抄表事件类型”，包括：
            001，电费结算抄表
            002，稽查抄表
            003，线损关口抄表
            004，分次结算第1...N-1次抄表
            005，电费结算仿真抄表
            006，漏抄
            007，估抄
            008，业扩变更结算抄表',
  `plan_type_code` varchar(16) NULL COMMENT '抄表计划类型：正常计划、稽查计划、临时计划等。',
  `org_no` varchar(32) NOT NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `amt_ym` mediumint(6) NOT NULL COMMENT '电费年月，此处用于描述抄表年月',
  `reader_no` varchar(32) NULL COMMENT '抄表员工号，抄表员的人员代码',
  `mr_mode_code` varchar(8) NULL COMMENT '抄表方式：引用国家电网公司营销管理代码类集: 5110.31 电能计量抄表方式/采集方式分',
  `last_mr_date` datetime NULL COMMENT '上次抄表日期：用于存放用户上次计费抄表日期。',
  `plan_mr_date` varchar(8) NULL COMMENT '计划抄表日期：规定的抄表日期，抄表例日的实例。',
  `plan_mr_time` datetime NULL COMMENT '计划抄表时间：用于自动化抄表的单个抄表计划中抄表数据定时获取。',
  `mrm_no` varchar(16) NULL COMMENT '抄表机编码，下载抄表数据时记录，防止下一次下载抄表数据时未上传数据被覆盖。',
  `plan_status` varchar(8) NULL COMMENT '当前计划状态，引用代码“抄核状态代码”，包括：
            00，初始化：生成计划时
            01，数据准备：准备数据后
            02，数据下载：抄表机下载后
            03，录入：录入手工抄表数据后
            04，上装：抄表机抄表上装后
            05，复核：复核完成。
            07，电量电费计算
            08，电量电费审核
            09，发行',
  `finish_flag` varchar(1) NULL COMMENT '抄表完成标识：已经获取更新本次抄见示数。',
  `usage_type_code` varchar(8) NULL COMMENT '定义计量点的主要用途，引用国家电网公司营销管理代码类集:5110.19电能计量点类型分类与代码（01售电侧结算、02台区供电考核、03线路供电考核、04指标分析、05趸售供电关口、06地市供电关口、07省级供电关口、08跨省输电关口、09跨区输电关口、10跨国输电关口、11发电上网关口......）',
  `calc_date` datetime NULL COMMENT '电费计算日期',
  `send_date` datetime NULL COMMENT '电费发行日期',
  `actual_date` datetime NULL COMMENT '实际抄表日期',
  `remark` varchar(256) NULL COMMENT '备注',
  `tmp_cons_no` mediumtext NULL COMMENT '产生的临时抄表计划用户编号用逗号分割，数据准备时使用',
  `data_prepare_time` datetime NULL COMMENT '抄表数据准备时间',
  `finish_status` varchar(8) NULL COMMENT '自动准备完成状态：如果该抄表计划用于自动抄表，用于记录自动抄表完成状态：如：数据准备完成、抄表完成，抄表异常等',
  `auto_ready_flag` int(11) NULL COMMENT '是否自动抄表标记，0为否，1为是',
  `step_finish_code` char(8) NULL COMMENT '00：未准备 01：准备失败 02：已抄 03：未抄…',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `period_code` varchar(8) NULL COMMENT '抄表周期，引用营销代码标准5110.2抄表周期分类与代码，包括：1，每月  2，双月 3，每月多次',
  `plan_flag` varchar(64) NULL COMMENT '描述多个计划同一批次处理以及每个计划完成状态，格式：唯一序列#状态',
  `ope_type` varchar(2) NULL COMMENT '操作类型(空或01数据准备，02档案调整，03另发及销户)',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_plan_day` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `event_type` varchar(8) NULL COMMENT '抄表事件类型，引用代码“抄表事件类型”，包括：
            001，电费结算抄表
            002，稽查抄表
            003，线损关口抄表
            004，分次结算第1...N-1次抄表
            005，电费结算仿真抄表
            006，漏抄
            007，估抄
            008，业扩变更结算抄表',
  `mr_mode_code` varchar(8) NULL COMMENT '抄表方式：引用国家电网公司营销管理代码类集: 5110.31 电能计量抄表方式/采集方式分',
  `period_num` int(11) NULL COMMENT '用于区分多次抄表时第几期抄表',
  `mr_day` int(11) NULL COMMENT '抄表例日值：用代码表示，根据抄表例日的配置范围进行选取，如：1-30、月末零点、每日等。',
  `period_code` varchar(8) NULL COMMENT '抄表周期，引用营销代码标准5110.2抄表周期分类与代码，包括：
            1，每月
            2，双月
            3，每月多次',
  `mon_interval` int(11) NULL COMMENT '抄表间隔月份数，一个月、两个月、三个月等，用数字表示，单位为月份数。',
  `latest_mr_mon` varchar(6) NULL COMMENT '记录最近一次的抄表月份，抄表复核完成或电费发行时更新。',
  `effect_flag` varchar(1) NULL COMMENT '生效标志',
  `status_date` datetime NULL COMMENT '状态时间',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_sect` (
  `id` varchar(32) NOT NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则',
  `name` varchar(256) NULL COMMENT '抄表段名称',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `attr` varchar(256) NULL COMMENT '描述抄表段属性，如：居民、动力等',
  `group_no` varchar(16) NULL COMMENT '为方便抄表管理抄表员自定义的抄表段组将多个抄表段归纳起来的名称',
  `group_remark` varchar(256) NULL COMMENT '描述该抄表段组组成说明等属性',
  `effect_flag` varchar(1) NULL COMMENT '生效标志',
  `status_date` datetime NULL COMMENT '状态时间',
  `mr_type` varchar(8) NULL COMMENT '抄表段分类:非市场化抄表段，市场化直接交易抄表段，市场化零售抄表段)',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `idx` int(10) unsigned NULL COMMENT '序号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_r_tmnl_run` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识',
  `cp_no` varchar(32) NULL COMMENT '本实体记录的唯一标识',
  `status_code` varchar(8) NULL COMMENT '终端的运行状态，运行、停运、待装。',
  `terminal_addr` varchar(32) NULL COMMENT '终端通信的地址码信息。',
  `coll_mode` varchar(8) NULL COMMENT '230MHz、GPRS、CDMA、电话网、电力线、微功率电台、光纤、其它。',
  `terminal_type_code` varchar(8) NULL COMMENT '负荷管理终端、客户电能量终端、配变终端、配变监控终端、低压集中器、低压采集终端、采集模块。',
  `factory_code` varchar(16) NULL COMMENT '终端的生产厂家。',
  `speaker_flag` varchar(8) NULL COMMENT '是否外接扬声器。',
  `speaker_dist` int(11) NULL COMMENT '扬声器与终端的距离。',
  `work_ps` varchar(256) NULL COMMENT '工作电源取自何处。',
  `ps_line_len` int(11) NULL COMMENT '终端的电源线长度。',
  `instl_loc_diagram` varchar(32) NULL COMMENT '终端在配电房的安装位置图',
  `wiring_diagram` varchar(32) NULL COMMENT '受电工程电气主接线图',
  `harmonic_dev_flag` varchar(8) NULL COMMENT '1已接谐波动装置 0未接谐波装置',
  `ps_ensure_flag` varchar(8) NULL COMMENT '1是交流采样 0 非交流采样',
  `eliminate_flag` varchar(8) NULL COMMENT '1是交流采样 0 非交流采样',
  `ac_sampling_flag` varchar(8) NULL COMMENT '1是交流采样 0 非交流采样',
  `gate_attr_flag` varchar(8) NULL COMMENT '1-常开 2-常闭',
  `prio_ps_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.15供电方式分类与代码（11单路公用线、12单路专线、21双路电源，一主供（公用线）一备用（公用线）、22双路电源，一主供（专线）一备用（公用线）、23双路电源，一主供（专线）一备用（专线）、24双路电源，独立常供、低压切换、25双路电源，独立常供、不切换（公用线）、26双路电源，独立常供、不切换（专线）、31两路以上电源供电、互为备用（公用线）、32两路以上电源供电、互为备用（专线）......）',
  `protocol_code` varchar(8) NULL COMMENT '采用的通讯规约版本，如：04 版本规约、96版规约等',
  `freeze_mode` varchar(8) NULL COMMENT '冻结的方式，如：01定时冻结，02立即冻结，03出、入冬与出、入夏电量冻结等',
  `freeze_cycle_num` int(11) NULL COMMENT '冻结周期数',
  `max_load_curve_days` int(11) NULL COMMENT '负荷曲线的最大天数',
  `run_date` date NULL COMMENT '终端的投运日期',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `org_no` varchar(32) NULL COMMENT '供电单位编号',
  `antenna_height` smallint(6) NULL COMMENT '天线的高度',
  `feeder_length` smallint(6) NULL COMMENT '馈线长度',
  `ctrl_flag` varchar(8) NULL COMMENT '是否可控标志:1可控、0不可控',
  `coll_flag` varchar(8) NULL COMMENT '是否可采标志:1可采、0不可采',
  `sys_id` bigint(20) NULL COMMENT '厂家代码：表示这个终端是归属于哪个系统集成厂家',
  `broadcast_station_no` varchar(32) NULL COMMENT '电台编码',
  `lead_length_impluse` mediumint(9) NULL COMMENT '脉冲线长度',
  `lead_length_485` mediumint(9) NULL COMMENT '485线长度',
  `circumstance_photo1` varchar(32) NULL COMMENT '安装环境相片1',
  `circumstance_photo2` varchar(32) NULL COMMENT '安装环境相片2',
  `circumstance_photo3` varchar(32) NULL COMMENT '安装环境相片3',
  `wiring_mode` varchar(8) NULL COMMENT '接线方式',
  `circumstance_photo4` varchar(32) NULL COMMENT '安装环境相片4',
  `maint_org_no` varchar(32) NULL COMMENT '维护单位',
  `inst_attr` varchar(8) NULL COMMENT '安装性质',
  `prj_no` varchar(256) NULL COMMENT '工程期数',
  `ground_line_loc` varchar(256) NULL COMMENT '接地引出线位置',
  `channel_no` varchar(8) NULL COMMENT '信道编号',
  `wiring_diagram2` varchar(32) NULL COMMENT '一次接线图',
  `to_ant_dist` mediumint(9) NULL COMMENT '与天线距离',
  `ant_shelf_height` mediumint(9) NULL COMMENT '天线架高',
  `alarm_line_flag` varchar(8) NULL COMMENT '报警线引出标志',
  `feeder_model` varchar(8) NULL COMMENT '馈线型号',
  `alarm_dev` varchar(256) NULL COMMENT '报警设备',
  `alarm_loc` varchar(256) NULL COMMENT '报警安装位置',
  `ant_inst_loc` varchar(256) NULL COMMENT '天线安装位置',
  `power_line_loc` varchar(256) NULL COMMENT '220电源引出线位置',
  `lightning_height` mediumint(9) NULL COMMENT '避雷针高度',
  `dev_name` varchar(256) NULL COMMENT '设备名称:设备名称',
  `dev_psdesc` varchar(256) NULL COMMENT '设备电源描述:设备电源描述',
  `inst_collbox_flg` varchar(8) NULL COMMENT '是否安装采集箱:0:否;1:是',
  `cover_rang` varchar(256) NULL COMMENT '覆盖范围:覆盖范围',
  `channel_up` varchar(8) NULL COMMENT '上行通道',
  `channel_up_bak` varchar(8) NULL COMMENT '上行备用通道',
  `channel_down` varchar(8) NULL COMMENT '下行通道',
  `carr_freq` varchar(8) NULL COMMENT '载波中心频率',
  `chip_manuf` varchar(8) NULL COMMENT '芯片厂家',
  `comm_port` varchar(8) NULL COMMENT '通讯端口：集中器与网络表相接网络表的端口号，借用网络表通讯模块通讯用。',
  `comm_mode` varchar(8) NULL COMMENT '通讯方式，终端与表通讯方式',
  `baudrate_code` varchar(16) NULL COMMENT '波特率:不同的电能表的波特率是不同的',
  `serial_para` varchar(8) NULL COMMENT '串口参数',
  `antenna_type` varchar(8) NULL COMMENT '天线类型：八木天线、内置小全向天线、外置小全向天线、内置、外置、高增益、485、其他',
  `terminal_loc` varchar(256) NULL COMMENT '终端安装位置',
  `tmnl_id` bigint(20) NULL COMMENT '运行终端标识',
  `tmnl_mode` varchar(8) NULL COMMENT '终端型号:终端厂家生产各类终端的标识。',
  `collection_address` varchar(32) NULL COMMENT '所属采集器通信地址',
  `online_status` varchar(8) NULL COMMENT '在线状态',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_rca_p_task` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录唯一标识，产生规则为流水号',
  `object_id` bigint(20) NOT NULL COMMENT '策略应用执行过程中的明细信息id',
  `cons_id` bigint(20) NOT NULL COMMENT '用户标识',
  `cons_no` varchar(16) NOT NULL COMMENT '用户编号',
  `cons_name` varchar(256) NULL COMMENT '用户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `handle_time` timestamp NOT NULL COMMENT '策略执行时间',
  `remark` varchar(4000) NULL COMMENT '备注：记录策略应用执行过程的日志信息。',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人员',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新人员',
  `task_type` varchar(8) NOT NULL COMMENT '延期类型：01-策略延期   02-停电前通知延期',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_app` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `app_no` varchar(16) NULL COMMENT '工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `cust_id` bigint(20) NULL COMMENT '客户的唯一标识，变更的时候用于对应客户子域中的客户和申请客户自然信息中的客户信息',
  `main_app_id` bigint(20) NULL COMMENT '对于分户或并户等一个工作有多个用户申请的情况，主申请信息标识表示和关联哪个是主申请信息标识。
            如分户，原户为主申请信息标识，其他户的主申请信息标识则为原户的申请信息标识',
  `app_mode` varchar(8) NULL COMMENT '提出用电申请的方式
            01 营业厅、02 95598、03 服务平台',
  `handle_dept_no` varchar(16) NULL COMMENT '受理申请的供电企业的部门代码',
  `handle_time` datetime NULL COMMENT '受理申请的时间',
  `cons_id` bigint(20) NULL COMMENT '用电客户的唯一标识，变更的时候用于对应客户子域中的用电客户',
  `cons_no` varchar(16) NULL COMMENT '用电客户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `cons_name` varchar(256) NULL COMMENT '用户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `cust_query_no` varchar(32) NULL COMMENT '存储客户提供的自己熟悉的一串标识码，客户通过各种服务渠道可以通过这个查询号来查询自己用电的信息，如客户有多个用电地址，可提供不同的查询号',
  `tmp_pay_rela_no` varchar(16) NULL COMMENT '方便收费操作，用户间建立的松散的缴费关系的标识，可根据此编号缴费，系统显示该编号的所有客户欠费记录，但用户间不能互相共用余额',
  `orgn_cons_no` varchar(16) NULL COMMENT '原用户编号，用于系统升级的时候用户编号重新编号可以在一段时间内继续使用原用户编号查询用户信息',
  `cons_sort_code` varchar(8) NULL COMMENT '用户一种常用的分类方式，方便用户的管理
            01 高压，02 低压非居民，03 低压居民',
  `elec_addr` varchar(256) NULL COMMENT '用电客户的用电地址',
  `trade_code` varchar(8) NULL COMMENT '用电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `elec_type_code` varchar(8) NULL COMMENT '用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `shift_no` varchar(8) NULL COMMENT '用电客户的生产班次分类
            引用国家电网公司营销管理代码类集:5110.6用电客户生产班次代码
            单班，二班，三班，连续生产',
  `lode_attr_code` varchar(8) NULL COMMENT '负荷的重要程度分类
            引用国家电网公司营销管理代码类集:5110.44负荷类别分类与代码
            一类，二类，三类',
  `volt_code` varchar(8) NULL COMMENT '用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `hec_industry_code` varchar(8) NULL COMMENT '依据国家最新的高耗能行业划分',
  `holiday` varchar(32) NULL COMMENT '周休日通过数字连续表示周休哪几天，类似于飞机航班日期表示，如1.2.3,表示星期一星期二和星期三休息。',
  `notify_mode` varchar(30) NULL COMMENT '用户每月电费的通知方式,引用国家电网公司营销管理代码类集:5110.57催费方式分类与代码:短信，通知单，电话，传真，E-MAIL等',
  `settle_mode` varchar(8) NULL COMMENT '用于区分是否分期结算
            01 分期结算，02 抄表结算',
  `ps_org_no` varchar(32) NULL COMMENT '供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `transfer_code` varchar(8) NULL COMMENT '标识客户是否是转供相关客户，如果涉及转供，是属于转供户还是被转供户
            引用国家电网公司营销管理代码类集:5110.35 转供标志分类与代码
            无转供，转供户，被转供户',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则。',
  `note_type_code` varchar(8) NULL COMMENT '用电客户每月电费默认打印的票据类型
            引用国家电网公司营销管理代码类集:5110.107票据类型
            普通发票，增值税发票，收据，无',
  `tmp_flag` varchar(8) NULL COMMENT '表示是否是临时用电的用电客户，且属于哪种临时用电
            01 装表临时用电，02 无表临时用电，03 非临时用电',
  `tmp_trade_code` varchar(8) NULL COMMENT '临时用电用户分类(为营商环境添加),01铁路、02公路、03桥梁、04公园、05绿道、06轨道交通、07农业水利排灌',
  `tmp_date` datetime NULL COMMENT '临时用电用户临时用电的到期日期',
  `contract_cap` double(16,6) NULL,
  `orgn_contract_cap` double(16,6) NULL,
  `t_contract_cap` double(16,6) NULL,
  `app_run_cap` double(16,6) NULL,
  `orgn_run_cap` double(16,6) NULL,
  `t_run_cap` double(16,6) NULL,
  `bgn_date` datetime NULL COMMENT '变更用电时提出的申请业务的执行起日期，如对暂拆业务是用电客户申请时提出的要求暂拆日期。',
  `end_date` datetime NULL COMMENT '变更用电时提出的申请业务的执行止日期，如对暂拆业务是用电客户申请时提出的计划复装日期。',
  `reason` varchar(256) NULL COMMENT '客户申请此业务原因描述。如对不装表临时用电延期业务申请时候提出的延期原因的记录，对提出申请校验业务的原因记录等。',
  `shift_in_cap` double(16,6) NULL,
  `shift_out_cap` double(16,6) NULL,
  `permenant_reduce_flag` varchar(8) NULL COMMENT '此属性针对减容业务，表明是否永久性减容
            01 永久性减容  02 临时性减容',
  `content` varchar(256) NULL COMMENT '申请变更的内容描述信息
            如批量更改线路台区时候申请更改的具体内容，线路改成哪条，台区改成哪个等',
  `st_upq` double(16,6) NULL,
  `longterm_cap` double(16,6) NULL,
  `power_usage` varchar(256) NULL COMMENT '预期用电的电力的用途描述。用电大项目前期咨询需要填写的内容。',
  `dmd_date` datetime NULL COMMENT '用电申请时客户提出的要求用电日期',
  `app_type_code` varchar(8) NULL COMMENT '办理客户申请确定业务时候客户要求申请的业务类型。
            此属性只处理客户申请确定业务，其他业务时本属性为空，其他业务本身的业务类型保存在流程实例中。
            引用国家电网公司营销管理代码类集:5110.47 新装、增容及变更用电业务受理类别分类与代码
            低压居民新装，低压非居民新装，小区新装，高压新装，装表临时用电',
  `handle_flag` varchar(8) NULL COMMENT '办理客户申请确定业务时候表示申请是否能被受理
            01 正式受理，02 暂不能受理',
  `refuse_reason` varchar(256) NULL COMMENT '办理客户申请确定业务时候的不能受理的原因',
  `rela_app_code` varchar(16) NULL COMMENT '用于客户申请确认转为正式受理时记录正式受理的申请编号
            通过此编号可以关联客户申请确定工作单和正式受理的工作单',
  `remark` varchar(256) NULL COMMENT '申请的其他需要说明的信息',
  `mrd_factor_code` varchar(8) NULL COMMENT '用于表示用电客户的抄表难度情况， 用于抄表员的工作量管理。可根据各地情况确定。如住在高层的居民，可能是1.1,住在平房的居民，可能是0 .8。',
  `prio_code` varchar(8) NULL COMMENT '用户重要性等级：特级、一级、二级、临时',
  `status_code` varchar(8) NULL COMMENT '客户状态',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `rural_cons_code` varchar(8) NULL COMMENT '用于区分是否为农网用电客户，对城乡类别进行分类编码，引用国家电网公司营销管理代码类集5110.104 处理现场分类与代码：01 城市   02 农村  03 特殊边远山区',
  `rrio_code` varchar(8) NULL COMMENT '用户重要性等级：特级、一级、二级、临时',
  `app_status` int(11) NULL COMMENT '工单状态标识,0:历史工单,1:正常归档，2：终止归档',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。在现场勘查环节录入该信息。后付费用户选择03，费控用户选择01或是04',
  `busi_scale` varchar(8) NULL COMMENT '企业规模：busiScale 01空，02大型企业、03中型企业、04小微企业、05其他',
  `client_type` varchar(4) NULL COMMENT '01-微信   02-APP  03-客服  04-营销系统',
  `chk_cycle` int(11) NULL COMMENT '检查周期(单位：月)：用于存放客户检查周期信息，便于周期检查计划制定时，获取参数。',
  `last_chk_date` datetime NULL COMMENT '上次检查日期：用于存放客户上次检查日期，默认为客户的开户日期。',
  `checker_no` varchar(32) NULL COMMENT '人员编号：分管检查人员的人员编号。',
  `orgn_elec_type_code` varchar(8) NULL COMMENT '原来的用电地址',
  `orgn_volt_code` varchar(8) NULL COMMENT '原来的电压等级',
  `orgn_elec_addr` varchar(256) NULL COMMENT '原来的用电客户的用电地址',
  `orgn_cons_name` varchar(256) NULL COMMENT '原来的客户名称',
  `sms_or_not` varchar(8) NULL COMMENT '是否发送短信',
  `market_prop_sort` varchar(8) NULL COMMENT '市场化用户分类：01 批发用户,02 零售用户,0301 普通代购用户,0302 正当退市转代购用户,0303 无正当理由退市转代购用户,0304 有燃煤自发电代购用户,0305 高耗能代购用户,0306 电网代购用户,0307 优先用户',
  `submit_time` datetime NULL COMMENT '资料提交时间，在预受理启动流程时，查询预受理资料表进行取值',
  `supervise_no` varchar(64) NULL COMMENT '监管平台编号',
  `three_zero_flag` varchar(1) NULL COMMENT '是否是三零  1是 0 否',
  `zero_investment_flag` varchar(1) NULL COMMENT '是否零投资  1是 0 否',
  `investment_amount` decimal(18,2) NULL COMMENT '投资金额',
  `economical_flag` varchar(1) NULL COMMENT '省钱标志   1是  0否',
  `economical_amount` decimal(18,2) NULL COMMENT '节省的金额',
  `auth_real_per` varchar(2) NULL COMMENT '是否刷脸办电 00 是, 01 否',
  `transactors_type` varchar(2) NULL COMMENT '办理人身份 00 产权人、01 法人代表、 02 经办人',
  `ps_num_code` varchar(8) NULL COMMENT '电源数目',
  `gc_date` datetime NULL COMMENT '发电客户的首次并网日期',
  `abso_mode` varchar(8) NULL COMMENT '发电客户发电量的消纳方式
            引用国家电网公司营销管理代码类集
            01 全部自用 02 全部上网  03自发自用余电上网',
  `gc_type` varchar(8) NULL COMMENT '客户类别：
            01 同一法人
            02 不同法人
            03 居民客户',
  `invest_mode` varchar(8) NULL COMMENT '分布式电源的投资模式：
            01 自投资
            02 合同能源类型
            03 其他',
  `cen_gov_sub` varchar(8) NULL COMMENT '中央财政补助模式：
            01 金太阳
            02 金屋顶
            03 度电补助
            04 光电建筑一体化',
  `pro_gra` varchar(8) NULL COMMENT '省级是否补助：
            01 是
            02 否',
  `city_gra` varchar(8) NULL COMMENT '市级是否补助：
            01 是
            02 否',
  `county_gra` varchar(8) NULL COMMENT '县级是否补助：
            01 是
            02 否',
  `taxer_type` varchar(8) NULL COMMENT '纳税人类型：
            01 一般纳税人
            02 非一般纳税人',
  `switch_type` varchar(8) NULL COMMENT '接入方式
            01 用户侧 02公共电网',
  `inst_loc` varchar(256) NULL COMMENT '安装的物理位置',
  `elec_gener_type` varchar(8) NULL COMMENT '发电方式',
  `owner_classify` varchar(8) NULL COMMENT '业主分类',
  `owner_property` varchar(8) NULL COMMENT '业主性质',
  `resource_area` varchar(8) NULL COMMENT '01 Ⅰ类资源区        02 Ⅱ类资源区        03Ⅲ类资源区',
  `value_added_tax` varchar(32) NULL COMMENT '百分数',
  `orgn_market_prop_sort` varchar(8) NULL COMMENT '原市场化用户分类    01 批发用户,02 零售用户,0301 普通代购用户,0302 正当退市转代购用户,0303 无正当理由退市转代购用户,0304 有燃煤自发电代购用户,0305 高耗能代购用户,0306 电网代购用户,0307 优先用户',
  `tmp_type` varchar(8) NULL COMMENT '临时用电类型  ：01 正常   02 突发事件',
  `impact_calc_flag` varchar(8) NULL COMMENT '影响算费标志  1 是 0 否，档案普查修改环节发送写入',
  `enterprise_property` varchar(8) NULL COMMENT '企业性质：01 国有经济组织、02 集体经济组织、03 民营经济组织、04 外资经济组织、05 混合所有制经济组织、06 非经济组织',
  `ac_charging_pile_num` int(11) NULL COMMENT '交流充电桩（台）',
  `dc_charging_pile_num` int(11) NULL COMMENT '直流充电桩（台）',
  `swap_station_num` int(11) NULL COMMENT '换电站（台）',
  `charging_gun_num` int(11) NULL COMMENT '充电枪（个）',
  `manage_org` varchar(8) NULL COMMENT '管理机构：01 自有电厂、02 并网新能源',
  `combined_meter_flag` varchar(1) NULL COMMENT '合表用户标志  1 是  0 否',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_app_arc` (
  `id` bigint(20) NOT NULL COMMENT '申请信息标识：  本实体记录的唯一标识，产生规则为流水号',
  `app_no` varchar(16) NULL COMMENT '申请编号：  工作单的外部唯一标识，引用国家电网公司营销管理代码类集:5110.48  业务受理编号规则',
  `cust_id` bigint(20) NULL COMMENT '客户标识：  客户的唯一标识，变更的时候用于对应客户子域中的客户和申请客户自然信息中的客户信息',
  `main_app_id` bigint(20) NULL COMMENT '主申请信息标识：  对于分户或并户等一个工作有多个用户申请的情况，主申请信息标识表示和关联哪个是主申请信息标识。
            如分户，原户为主申请信息标识，其他户的主申请信息标识则为原户的申请信息标识',
  `app_mode` varchar(8) NULL COMMENT '申请方式：  提出用电申请的方式
            01 营业厅、02 95598、03 服务平台',
  `handle_dept_no` varchar(16) NULL COMMENT '受理部门：  受理申请的供电企业的部门代码',
  `handle_time` datetime NULL COMMENT '受理时间：  受理申请的时间',
  `cons_id` bigint(20) NULL COMMENT '用户标识：  用电客户的唯一标识，变更的时候用于对应客户子域中的用电客户',
  `cons_no` varchar(16) NULL COMMENT '用户编号：  用电客户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `cons_name` varchar(256) NULL COMMENT '用户名称：  用户的名称，一般等于客户实体中的客户名称，但也允许附加上一些非自然的信息。如 XXX（东城），便于通过用户名称直接识别。',
  `cust_query_no` varchar(32) NULL COMMENT '自定义查询号：  存储客户提供的自己熟悉的一串标识码，客户通过各种服务渠道可以通过这个查询号来查询自己用电的信息，如客户有多个用电地址，可提供不同的查询号',
  `tmp_pay_rela_no` varchar(16) NULL COMMENT '临时缴费关系号：  方便收费操作，用户间建立的松散的缴费关系的标识，可根据此编号缴费，系统显示该编号的所有客户欠费记录，但用户间不能互相共用余额',
  `orgn_cons_no` varchar(16) NULL COMMENT '原用户编号：  原用户编号，用于系统升级的时候用户编号重新编号可以在一段时间内继续使用原用户编号查询用户信息',
  `cons_sort_code` varchar(8) NULL COMMENT '用户分类：  用户一种常用的分类方式，方便用户的管理
            01 高压，02 低压非居民，03 低压居民',
  `elec_addr` varchar(256) NULL COMMENT '用电地址：  用电客户的用电地址',
  `trade_code` varchar(8) NULL COMMENT '行业分类：  用电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `elec_type_code` varchar(8) NULL COMMENT '用电类别：  用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `shift_no` varchar(8) NULL COMMENT '生产班次：  用电客户的生产班次分类
            引用国家电网公司营销管理代码类集:5110.6用电客户生产班次代码
            单班，二班，三班，连续生产',
  `lode_attr_code` varchar(8) NULL COMMENT '负荷性质：  负荷的重要程度分类
            引用国家电网公司营销管理代码类集:5110.44负荷类别分类与代码
            一类，二类，三类',
  `volt_code` varchar(8) NULL COMMENT '供电电压：  用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码
            引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `hec_industry_code` varchar(8) NULL COMMENT '高耗能行业类别：  依据国家最新的高耗能行业划分',
  `holiday` varchar(32) NULL COMMENT '厂休日：  周休日通过数字连续表示周休哪几天，类似于飞机航班日期表示，如1.2.3,表示星期一星期二和星期三休息。',
  `notify_mode` varchar(30) NULL COMMENT '用户每月电费的通知方式,引用国家电网公司营销管理代码类集:5110.57催费方式分类与代码:短信，通知单，电话，传真，E-MAIL等',
  `settle_mode` varchar(8) NULL COMMENT '电费结算方式：  用于区分是否分期结算
            01 分期结算，02 抄表结算',
  `ps_org_no` varchar(32) NULL COMMENT '供电单位：  供电单位编码，一般是指的用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `transfer_code` varchar(8) NULL COMMENT '转供标志：  标识客户是否是转供相关客户，如果涉及转供，是属于转供户还是被转供户
            引用国家电网公司营销管理代码类集:5110.35 转供标志分类与代码
            无转供，转供户，被转供户',
  `note_type_code` varchar(8) NULL COMMENT '票据类型：  用电客户每月电费默认打印的票据类型
            引用国家电网公司营销管理代码类集:5110.107票据类型
            普通发票，增殖税发票，收据，无',
  `tmp_flag` varchar(8) NULL COMMENT '临时用电标志：  表示是否是临时用电的用电客户，且属于哪种临时用电
            01 装表临时用电，02 无表临时用电，03 非临时用电',
  `tmp_trade_code` varchar(8) NULL COMMENT '临时用电用户分类(为营商环境添加),01铁路、02公路、03桥梁、04公园、05绿道、06轨道交通、07农业水利排灌',
  `tmp_date` datetime NULL COMMENT '临时用电到期日期：  临时用电用户临时用电的到期日期',
  `contract_cap` double(16,6) NULL COMMENT '申请合同容量：  申请增加或减少的合同容量',
  `orgn_contract_cap` double(16,6) NULL COMMENT '原有合同容量：  增容或变更用电时候用电客户原有合同容量',
  `t_contract_cap` double(16,6) NULL COMMENT '合计合同容量：  合计合同容量对应客户核心模型中的用电客户的合同容量
            合计合同容量的计算公司分三种情况：
            增减容时：合计合同容量＝申请合同容量+原有合同容量＋转入合同容量－转出合同容量
            分户的分出户，并户的并入户：合计合同容量＝原有合同容量＋转入合同容量
            分户的原户，并户的被并户：合计合同容量＝原有合同容量－转出合同容量',
  `app_run_cap` double(16,6) NULL COMMENT '申请运行容量：  申请增加或减少的运行容量，主要处理合同容量不变，但实际运行容量要求减少的业务，如暂停或恢复，记录要求增加或减少的运行容量',
  `orgn_run_cap` double(16,6) NULL COMMENT '原有运行容量：  用电客户变更用电前的运行容量，新增客户运行容量等于合同容量，发生暂停等业务后运行容量才不等于合同容量',
  `t_run_cap` double(16,6) NULL COMMENT '合计运行容量：  合计运行容量＝申请运行容量＋原有运行容量',
  `bgn_date` datetime NULL COMMENT '申请执行起日期：  变更用电时提出的申请业务的执行起日期，如对暂拆业务是用电客户申请时提出的要求暂拆日期。',
  `end_date` datetime NULL COMMENT '申请执行止日期：  变更用电时提出的申请业务的执行止日期，如对暂拆业务是用电客户申请时提出的计划复装日期。',
  `reason` varchar(256) NULL COMMENT '申请原因：  客户申请此业务原因描述。如对不装表临时用电延期业务申请时候提出的延期原因的记录，对提出申请校验业务的原因记录等。',
  `shift_in_cap` double(16,6) NULL COMMENT '转入合同容量：  此属性是针对合同容量发生转移类业务，用于表示其他用电客户转入到本用电客户的合同容量，如并户的时候，被并户转入到并入户的合同容量。',
  `shift_out_cap` double(16,6) NULL COMMENT '转出合同容量：  此属性是针对合同容量发生转移类业务，用于表示用电客户转出给其他用电客户的合同容量，如分户的时候，原户转出给分出户的合同容量。',
  `permenant_reduce_flag` varchar(8) NULL COMMENT '是否永久性减容：  此属性针对减容业务，表明是否永久性减容
            01 永久性减容  02 临时性减容',
  `content` varchar(256) NULL COMMENT '申请变更内容：  申请变更的内容描述信息
            如批量更改线路台区时候申请更改的具体内容，线路改成哪条，台区改成哪个等',
  `st_upq` double(16,6) NULL COMMENT '近期用电容量：  此属性针对用电大项目前期咨询业务，表示用电大项目预计的近期用电容量',
  `longterm_cap` double(16,6) NULL COMMENT '远期用电容量：  此属性针对用电大项目前期咨询业务，表示用电大项目预计的远期用电容量',
  `power_usage` varchar(256) NULL COMMENT '电力用途：  预期用电的电力的用途描述。用电大项目前期咨询需要填写的内容。',
  `dmd_date` datetime NULL COMMENT '要求用电日期：  用电申请时客户提出的要求用电日期',
  `app_type_code` varchar(8) NULL COMMENT '申请业务类型：  办理客户申请确定业务时候客户要求申请的业务类型。
            此属性只处理客户申请确定业务，其他业务时本属性为空，其他业务本身的业务类型保存在流程实例中。
            引用国家电网公司营销管理代码类集:5110.47 新装、增容及变更用电业务受理类别分类与代码
            低压居民新装，低压非居民新装，小区新装，高压新装，装表临时用电',
  `handle_flag` varchar(8) NULL COMMENT '是否受理：  办理客户申请确定业务时候表示申请是否能被受理
            01 正式受理，02 暂不能受理',
  `refuse_reason` varchar(256) NULL COMMENT '不能受理原因：  办理客户申请确定业务时候的不能受理的原因',
  `rela_app_code` varchar(16) NULL COMMENT '确定申请编号：  用于客户申请确认转为正式受理时记录正式受理的申请编号
            通过此编号可以关联客户申请确定工作单和正式受理的工作单',
  `remark` varchar(256) NULL COMMENT '申请备注：  申请的其他需要说明的信息',
  `mrd_factor_code` varchar(8) NULL COMMENT '用于表示用电客户的抄表难度情况， 用于抄表员的工作量管理。可根据各地情况确定。如住在高层的居民，可能是1.1,住在平房的居民，可能是0 .8。',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号:抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则。',
  `prio_code` varchar(8) NULL COMMENT '用户重要性等级：特级、一级、二级、临时',
  `urban_rural_flag` varchar(8) NULL COMMENT '城乡类别：城市、农村、特殊边远地区',
  `pr_flag` char(2) NULL COMMENT '是否储备库项目01 是 02否',
  `rt_flag` varchar(8) NULL COMMENT '储备库项目退库标志 01 在库 02 退库申请中 03 已退库',
  `rt_date` datetime NULL COMMENT '储备库项目退库日期',
  `load_feature_code` varchar(8) NULL COMMENT '用户对应负荷特性，包含：一般负荷、连续性负荷',
  `security_cap` double(16,6) NULL COMMENT '用户保安设施对应负荷容量',
  `market_prop_sort` varchar(8) NULL COMMENT '市场化用户分类：01 批发用户,02 零售用户,0301 普通代购用户,0302 正当退市转代购用户,0303 无正当理由退市转代购用户,0304 有燃煤自发电代购用户,0305 高耗能代购用户,0306 电网代购用户,0307 优先用户',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人',
  `rural_cons_code` varchar(8) NULL COMMENT '用于区分是否为农网用电客户，对城乡类别进行分类编码，引用国家电网公司营销管理代码类集5110.104 处理现场分类与代码：01 城市   02 农村  03 特殊边远山区',
  `rrio_code` varchar(8) NULL COMMENT '用户重要性等级：特级、一级、二级、临时',
  `status_code` varchar(8) NULL COMMENT '客户状态',
  `app_status` int(11) NULL COMMENT '工单状态标识,0:历史工单,1:正常归档，2：终止归档',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。在现场勘查环节录入该信息。后付费用户选择03，费控用户选择01或是04',
  `busi_scale` varchar(8) NULL COMMENT '企业规模：busiScale 01空，02大型企业、03中型企业、04小微企业、05其他',
  `client_type` varchar(4) NULL COMMENT '01-微信   02-APP  03-客服  04-营销系统',
  `chk_cycle` int(11) NULL COMMENT '检查周期(单位：月)：用于存放客户检查周期信息，便于周期检查计划制定时，获取参数。',
  `last_chk_date` datetime NULL COMMENT '上次检查日期：用于存放客户上次检查日期，默认为客户的开户日期。',
  `checker_no` varchar(32) NULL COMMENT '人员编号：分管检查人员的人员编号。',
  `orgn_elec_type_code` varchar(8) NULL COMMENT '原来的用电地址',
  `orgn_volt_code` varchar(8) NULL COMMENT '原来的电压等级',
  `orgn_elec_addr` varchar(256) NULL COMMENT '原来的用电客户的用电地址',
  `orgn_cons_name` varchar(256) NULL COMMENT '原来的客户名称',
  `sms_or_not` varchar(8) NULL COMMENT '是否发送短信',
  `submit_time` datetime NULL COMMENT '资料提交时间，在预受理启动流程时，查询预受理资料表进行取值',
  `supervise_no` varchar(64) NULL COMMENT '监管平台编号',
  `three_zero_flag` varchar(1) NULL COMMENT '是否是三零  1是 0 否',
  `zero_investment_flag` varchar(1) NULL COMMENT '是否零投资  1是 0 否',
  `investment_amount` decimal(18,2) NULL COMMENT '投资金额',
  `economical_flag` varchar(1) NULL COMMENT '省钱标志   1是  0否',
  `economical_amount` decimal(18,2) NULL COMMENT '节省的金额',
  `auth_real_per` varchar(2) NULL COMMENT '是否刷脸办电 00 是, 01 否',
  `transactors_type` varchar(2) NULL COMMENT '办理人身份 00 产权人、01 法人代表、 02 经办人',
  `ps_num_code` varchar(8) NULL COMMENT '电源数目',
  `gc_date` datetime NULL COMMENT '发电客户的首次并网日期',
  `abso_mode` varchar(8) NULL COMMENT '发电客户发电量的消纳方式
            引用国家电网公司营销管理代码类集
            01 全部自用 02 全部上网  03自发自用余电上网',
  `gc_type` varchar(8) NULL COMMENT '客户类别：
            01 同一法人
            02 不同法人
            03 居民客户',
  `invest_mode` varchar(8) NULL COMMENT '分布式电源的投资模式：
            01 自投资
            02 合同能源类型
            03 其他',
  `cen_gov_sub` varchar(8) NULL COMMENT '中央财政补助模式：
            01 金太阳
            02 金屋顶
            03 度电补助
            04 光电建筑一体化',
  `pro_gra` varchar(8) NULL COMMENT '省级是否补助：
            01 是
            02 否',
  `city_gra` varchar(8) NULL COMMENT '市级是否补助：
            01 是
            02 否',
  `county_gra` varchar(8) NULL COMMENT '县级是否补助：
            01 是
            02 否',
  `taxer_type` varchar(8) NULL COMMENT '纳税人类型：
            01 一般纳税人
            02 非一般纳税人',
  `switch_type` varchar(8) NULL COMMENT '接入方式
            01 用户侧 02公共电网',
  `inst_loc` varchar(256) NULL COMMENT '安装的物理位置',
  `elec_gener_type` varchar(8) NULL COMMENT '发电方式',
  `owner_classify` varchar(8) NULL COMMENT '业主分类',
  `owner_property` varchar(8) NULL COMMENT '业主性质',
  `resource_area` varchar(8) NULL COMMENT '01 Ⅰ类资源区        02 Ⅱ类资源区        03Ⅲ类资源区',
  `value_added_tax` varchar(32) NULL COMMENT '百分数',
  `orgn_market_prop_sort` varchar(8) NULL COMMENT '原市场化用户分类    01 批发用户,02 零售用户,0301 普通代购用户,0302 正当退市转代购用户,0303 无正当理由退市转代购用户,0304 有燃煤自发电代购用户,0305 高耗能代购用户,0306 电网代购用户,0307 优先用户',
  `tmp_type` varchar(8) NULL COMMENT '临时用电类型  ：01 正常   02 突发事件',
  `impact_calc_flag` varchar(8) NULL COMMENT '影响算费标志  1 是 0 否，档案普查修改环节发送写入',
  `enterprise_property` varchar(8) NULL COMMENT '企业性质：01 国有经济组织、02 集体经济组织、03 民营经济组织、04 外资经济组织、05 混合所有制经济组织、06 非经济组织',
  `ac_charging_pile_num` int(11) NULL COMMENT '交流充电桩（台）',
  `dc_charging_pile_num` int(11) NULL COMMENT '直流充电桩（台）',
  `swap_station_num` int(11) NULL COMMENT '换电站（台）',
  `charging_gun_num` int(11) NULL COMMENT '充电枪（个）',
  `manage_org` varchar(8) NULL COMMENT '管理机构：01 自有电厂、02 并网新能源',
  `combined_meter_flag` varchar(1) NULL COMMENT '合表用户标志  1 是  0 否',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_app_cert_arc` (
  `id` bigint(20) NOT NULL COMMENT '申请证件标识：  本实体记录的唯一标识，产生规则为流水号',
  `app_id` bigint(20) NULL COMMENT '申请信息标识：  本实体记录的唯一标识，产生规则为流水号',
  `appn_id` bigint(20) NULL COMMENT '客户基本信息申请标识：  本实体记录的唯一标识，产生规则为流水号',
  `cert_id` bigint(20) NULL COMMENT '证件标识：  证件的唯一标识，变更的时候用于对应客户子域中的证件',
  `cert_type_code` varchar(8) NULL COMMENT '证件类型：  证件的种类
            引用GA/T 517-2004，如身份证、军人证、护照、营业执照、户口本、代码证、产权证、房卡证、台胞证、购房合同',
  `cert_name` varchar(256) NULL COMMENT '证件名称：  证件上的名称，如身份证上的姓名',
  `cert_no` varchar(32) NULL COMMENT '证件号码：  证件上的号码，如身份证号码',
  `cert_effect_date` date NULL COMMENT '证件的生效时间',
  `cert_expire_date` date NULL COMMENT '证件有效期的到期时间',
  `directory` varchar(256) NULL COMMENT '扫描件存放位置索引：  描述证件扫描件的存储路径',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '更新人',
  `auth_no` varchar(32) NULL COMMENT '实人认证流水号',
  `auth_mark` varchar(2) NULL COMMENT '实人认证标识',
  `party_type` char(2) NULL COMMENT '证件所属方',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_app_contact_arc` (
  `id` bigint(20) NOT NULL COMMENT '申请联系信息标识：  本实体记录的唯一标识，产生规则为流水号',
  `app_id` bigint(20) NULL COMMENT '申请信息标识：  本实体记录的唯一标识，产生规则为流水号',
  `appn_id` bigint(20) NULL COMMENT '客户基本信息申请标识：  本实体记录的唯一标识，产生规则为流水号',
  `contact_id` bigint(20) NULL COMMENT '联系信息标识：  联系信息的唯一标识，变更的时候用于对应客户子域的联系信息',
  `contact_mode` varchar(8) NULL COMMENT '联系类型：  联系信息的分类，区分其不同的用途
            01 电气联系人、02 帐务联系人、03 停送电联系人
            根据各地管理要求可以扩充',
  `contact_prio` int(11) NULL COMMENT '联系优先级：标识同一个联系类型下的联系信息的优先联系顺序，用数值小的标志优先级高的，如1和2比较，1代表优先级高，2代表优先级低',
  `contact_name` varchar(64) NULL COMMENT '联系人：  联系人的姓名',
  `gender` varchar(8) NULL COMMENT '性别：  联系人的性别说明代码
            01 男，02 女',
  `dept_no` varchar(32) NULL COMMENT '所在部门：  联系人所在单位的部门描述信息',
  `title` varchar(32) NULL COMMENT '职务/职称：  联系人的职务/职称描述信息',
  `office_tel` varchar(32) NULL COMMENT '办公电话：  联系人的办公电话，可存储多个',
  `backup_tel_fir` varchar(32) NULL COMMENT '备用电话1',
  `backup_tel_snd` varchar(32) NULL COMMENT '备用电话2',
  `homephone` varchar(32) NULL COMMENT '联系人的住宅电话，可存储多个',
  `mobile` varchar(32) NULL COMMENT '移动电话：  联系人的移动电话，可存储多个电话',
  `fax_no` varchar(32) NULL COMMENT '传真号码：  联系的传真号码，可存储多个',
  `addr` varchar(256) NULL COMMENT '联系地址：  联系的通讯地址',
  `postalcode` varchar(6) NULL COMMENT '邮编：  联系地址的邮编',
  `email` varchar(32) NULL COMMENT '电子邮箱：  联系的电子邮箱，可存储多个',
  `family_addr` varchar(256) NULL COMMENT '家庭住址：  联系人的家庭住址',
  `interest` varchar(256) NULL COMMENT '兴趣爱好：  联系人的兴趣爱好',
  `work` varchar(256) NULL COMMENT '工作经历：  联系人的工作经历',
  `contact_remark` varchar(256) NULL COMMENT '联系备注：  联系的其他相关信息描述',
  `subscribe_flag` varchar(8) NULL COMMENT '是否订阅',
  `profession` varchar(256) NULL COMMENT '职业：主要用于浙江客户基础信息同源管理',
  `qq` varchar(64) NULL COMMENT 'QQ号码',
  `webchat` varchar(64) NULL COMMENT '微信号',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '更新人',
  `birthday` date NULL COMMENT '出生日期',
  `cons_prio` char(2) NULL COMMENT '联系人优先级',
  `auth_no` varchar(32) NULL COMMENT '实人认证流水号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_app_data_arc` (
  `id` bigint(20) NOT NULL COMMENT '资料标识：  本实体记录的唯一标识，产生规则为流水号',
  `app_id` bigint(20) NULL COMMENT '申请信息标识：  本实体记录的唯一标识，产生规则为流水号',
  `elec_data_id` bigint(20) NULL COMMENT '用电资料id',
  `doc_no` varchar(32) NULL COMMENT '资料编号：  资料外部唯一标识',
  `type_code` varchar(32) NULL COMMENT '资料类别：  资料的分类
            01 申请报告，02 产权证明 等',
  `doc_name` varchar(256) NULL COMMENT '资料名称：  资料的名称说明',
  `copies` mediumint(5) NULL COMMENT '份数：  资料的份数',
  `act_code` varchar(16) NULL COMMENT '业务环节：  用于表示材料接收的业务环节代码
            如 高压新增的受理，高压增容的归档 等环节的代码',
  `recipient_name` varchar(64) NULL COMMENT '接收人：  资料接收人的姓名',
  `rcv_time` datetime NULL COMMENT '接收时间：  资料接收的时间',
  `rpt_date` datetime NULL COMMENT '报送时间：  资料报送的时间',
  `submit_name` varchar(64) NULL COMMENT '报送人：  资料报送人的姓名',
  `checker_name` varchar(64) NULL COMMENT '审查人：  资料的审查人姓名',
  `chk_date` datetime NULL COMMENT '审查时间：  资料的审查时间',
  `pass_code` char(2) NULL COMMENT '资料是否合格：  资料审查后是否合格:01 是，02 否',
  `opinion_explain` varchar(256) NULL COMMENT '审查意见说明：  审查的意见的说明',
  `data_remark` varchar(256) NULL COMMENT '资料说明：',
  `loc` varchar(256) NULL COMMENT '存放位置：  资料的物理存放位置',
  `directory` varchar(32) NULL COMMENT '存放电子文件位置：  资料的电子扫描文件的存放路径',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '更新人',
  `file_name` varchar(128) NULL COMMENT '文件名称',
  `ds_org_no` varchar(32) NULL COMMENT '设计单位编号',
  `drawing_source` varchar(256) NULL COMMENT '图纸来源单位',
  `if_standard` varchar(8) NULL COMMENT '是否使用标准套图',
  `design_unit` varchar(255) NULL COMMENT '设计单位',
  `use_code` int(11) NULL COMMENT '是否使用标准套图',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_batch_cust_app` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `app_id` bigint(20) NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `alloc_id` bigint(20) NULL COMMENT '用于关联批量客户分配信息，说明是由哪条批量客户分配信息生成的',
  `cons_no` varchar(16) NULL COMMENT '批量用电客户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `cons_name` varchar(256) NULL COMMENT '批量用电客户的名称',
  `cons_sort_code` varchar(8) NULL COMMENT '批量用电用户一种常用的分类方式，方便用户的管理
            02 低压非居民，03 低压居民',
  `elec_addr` varchar(256) NULL COMMENT '批量用电客户的用电地址',
  `trade_code` varchar(8) NULL COMMENT '批量用电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `elec_type_code` varchar(8) NULL COMMENT '批量用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `notify_mode` varchar(30) NULL COMMENT '批量用电客户每月电费的通知方式',
  `settle_mode` varchar(8) NULL COMMENT '批量用电客户用于区分是否分期结算的标志
            01 分期结算，02 抄表结算',
  `mr_difc_factor_code` varchar(8) NULL COMMENT '用于表示该批量批量用电客户的抄表难度情况， 用于抄表员的工作量管理。可根据各地情况确定。如住在高层的居民，可能是1.1,住在平房的居民，可能是0 .8。',
  `ps_org_no` varchar(32) NULL COMMENT '批量用电客户的直接供电管理单位编码',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则。',
  `contract_cap` double(16,6) NULL,
  `contact_name` varchar(64) NULL COMMENT '批量申请单户的联系人的姓名',
  `office_tel` varchar(32) NULL COMMENT '批量申请单户的的办公电话，可存储多个',
  `homefhone` varchar(32) NULL COMMENT '批量申请单户的的住宅电话，可存储多个',
  `mobile` varchar(32) NULL COMMENT '批量申请单户的的移动电话，可存储多个电话',
  `addr` varchar(256) NULL COMMENT '批量申请单户的的通讯地址',
  `postalcode` varchar(6) NULL COMMENT '批量申请单户的的邮编',
  `cert_type_code` varchar(8) NULL COMMENT '批量申请单户的证件的种类
            引用GA/T 517-2004，如身份证、军人证、护照、营业执照、户口本、代码证、产权证、房卡证、台胞证、购房合同',
  `cert_no` varchar(32) NULL COMMENT '批量申请单户的证件上的号码，如身份证号码',
  `cert_name` varchar(256) NULL COMMENT '批量申请单户的证件上的名称，如身份证上的姓名',
  `pay_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.105收费方式分类与代码。包括
            01 电力机构
            0101 坐收
            0102 走收
            0103 自助缴费终端
            02 金融机构
            0201 代收
            0202 特约委托
            0203 代扣
            0204 自助缴费终端
            03 非金融机构
            0301 代收
            0302 充值卡
            0303 自助缴费终端',
  `bank_code` varchar(8) NULL COMMENT '批量客户提供的扣款银行的代码',
  `bank_acct` varchar(32) NULL COMMENT '批量客户提供的扣款银行的帐号',
  `acct_name` varchar(256) NULL COMMENT '批量客户提供的银行扣款帐户名称',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `volt_code` varchar(8) NULL COMMENT '供电电压:用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码,引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `area_item` double(12,4) NULL COMMENT '每户面积：以平方米为单位',
  `orgn_cons_no` varchar(16) NULL COMMENT '原用户编号',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。在现场勘查环节录入该信息。后付费用户选择03，费控用户选择01或是04',
  `oper_type` varchar(8) NULL COMMENT '操作类型  1修改台区  2修改线路',
  `sms_mobile` varchar(32) NULL COMMENT '发送短信的手机号',
  `market_prop_sort` varchar(8) NULL COMMENT '市场化用户分类：01 普通代购用户、02 正当退市转代购用户、03 无正当理由退市转代购用户、04 有燃煤自发电代购用户、05 高耗能代购用户、06 市场化交易用户',
  `cust_type` varchar(8) NULL COMMENT '客户类型  01 用电  02 发电',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_batch_cust_app_arc` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `app_id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `alloc_id` bigint(20) NULL COMMENT '用于关联批量客户分配信息，说明是由哪条批量客户分配信息生成的',
  `cons_no` varchar(16) NULL COMMENT '批量用电客户的外部标识
            引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `cons_name` varchar(256) NULL COMMENT '批量用电客户的名称',
  `cons_sort_code` varchar(8) NULL COMMENT '批量用电用户一种常用的分类方式，方便用户的管理
            02 低压非居民，03 低压居民',
  `elec_addr` varchar(256) NULL COMMENT '批量用电客户的用电地址',
  `trade_code` varchar(8) NULL COMMENT '批量用电客户的行业分类代码
            引用国标GB/T 4754-2002',
  `elec_type_code` varchar(8) NULL COMMENT '批量用电客户的用电类别分类
            引用国家电网公司营销管理代码类集:5110.4 用电类别
            大工业用电，中小化肥，居民生活用电，农业生产用电，贫困县农业排灌用电',
  `notify_mode` varchar(8) NULL COMMENT '批量用电客户每月电费的通知方式
            引用国家电网公司营销管理代码类集:5110.57催费方式分类与代码
            短信，通知单，电话，传真，E-MAIL等',
  `settle_mode` varchar(8) NULL COMMENT '批量用电客户用于区分是否分期结算的标志
            01 分期结算，02 抄表结算',
  `mr_difc_factor_code` varchar(8) NULL COMMENT '用于表示该批量批量用电客户的抄表难度情况， 用于抄表员的工作量管理。可根据各地情况确定。如住在高层的居民，可能是1.1,住在平房的居民，可能是0 .8。',
  `ps_org_no` varchar(32) NULL COMMENT '批量用电客户的直接供电管理单位编码',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号，引用国家电网公司营销管理代码类集:5110.7 抄表段编号规则。',
  `contract_cap` double(16,6) NULL,
  `contact_name` varchar(64) NULL COMMENT '批量申请单户的联系人的姓名',
  `office_tel` varchar(32) NULL COMMENT '批量申请单户的的办公电话，可存储多个',
  `homefhone` varchar(32) NULL COMMENT '批量申请单户的的住宅电话，可存储多个',
  `mobile` varchar(32) NULL COMMENT '批量申请单户的的移动电话，可存储多个电话',
  `addr` varchar(256) NULL COMMENT '批量申请单户的的通讯地址',
  `postalcode` varchar(6) NULL COMMENT '批量申请单户的的邮编',
  `cert_type_code` varchar(8) NULL COMMENT '批量申请单户的证件的种类
            引用GA/T 517-2004，如身份证、军人证、护照、营业执照、户口本、代码证、产权证、房卡证、台胞证、购房合同',
  `cert_no` varchar(32) NULL COMMENT '批量申请单户的证件上的号码，如身份证号码',
  `cert_name` varchar(256) NULL COMMENT '批量申请单户的证件上的名称，如身份证上的姓名',
  `pay_mode` varchar(8) NULL COMMENT '引用国家电网公司营销管理代码类集:5110.105收费方式分类与代码。包括
            01 电力机构
            0101 坐收
            0102 走收
            0103 自助缴费终端
            02 金融机构
            0201 代收
            0202 特约委托
            0203 代扣
            0204 自助缴费终端
            03 非金融机构
            0301 代收
            0302 充值卡
            0303 自助缴费终端',
  `bank_code` varchar(8) NULL COMMENT '批量客户提供的扣款银行的代码',
  `bank_acct` varchar(32) NULL COMMENT '批量客户提供的扣款银行的帐号',
  `acct_name` varchar(256) NULL COMMENT '批量客户提供的银行扣款帐户名称',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `volt_code` varchar(8) NULL COMMENT '供电电压:用电客户的供电电压等级代码，多路电源时取电压等级最高的供电电压等级代码,引用《国家电网公司信息分类与代码体系－综合代码类集－电压等级代码表》',
  `area_item` double(12,4) NULL COMMENT '每户面积：以平方米为单位',
  `orgn_cons_no` varchar(16) NULL COMMENT '原用户编号',
  `ctl_mode` varchar(8) NULL COMMENT '费控类型（01-本地费控，02-本地量控，03-无，04-中心费控）。在现场勘查环节录入该信息。后付费用户选择03，费控用户选择01或是04',
  `oper_type` varchar(8) NULL COMMENT '操作类型  1修改台区  2修改线路',
  `sms_mobile` varchar(32) NULL COMMENT '发送短信的手机号',
  `market_prop_sort` varchar(8) NULL COMMENT '市场化用户分类：01 普通代购用户、02 正当退市转代购用户、03 无正当理由退市转代购用户、04 有燃煤自发电代购用户、05 高耗能代购用户、06 市场化交易用户',
  `cust_type` varchar(8) NULL COMMENT '客户类型  01 用电  02 发电',
  PRIMARY KEY (`id`, `app_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_cons_archive_survey` (
  `id` varchar(32) NOT NULL COMMENT '主键',
  `cons_id` bigint(20) NULL COMMENT '用户Id',
  `cons_no` varchar(32) NULL COMMENT '用户编号',
  `app_no` varchar(32) NULL COMMENT '工单编号',
  `main_app_no` varchar(32) NULL COMMENT '主工单编号',
  `finish_time` datetime NULL COMMENT '普查完成时间（工单归档时写入，即等于归档时间）',
  `create_time` datetime NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` datetime NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新人',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_ir_read_arc` (
  `id` bigint(20) NOT NULL COMMENT '装拆读数标识：  装拆读数的唯一标识',
  `meter_scheme_id` bigint(20) NULL COMMENT '电能表方案标识：  本实体记录的唯一标识号',
  `meter_id` bigint(20) NULL COMMENT '电能表标识：  电能表的唯一标识',
  `use_id` bigint(20) NULL COMMENT '用途标识：  计量点用途标识',
  `read_type_code` varchar(8) NULL COMMENT '示数类型：  引用国家电网公司营销管理代码类集:5110.75电能表示数类型分类与代码（111需量、112累加需量、113小时需量、114 30分钟需量、121正有功总、122正有功尖峰、123正有功峰、124正有功平、125正有功谷、131正无功、132正无功反向、233反无功总、221引用国家电网公司营销管理代码类集:5110.75电能表示数类型分类与代码（111需量、112累加需量、113小时需量、114 30分钟需量、121正有功总、122正有功尖峰、123正有功峰、124正有功平、125正有功谷、131正无功、132正无功反向、233反无功总、221反有功总、222反有功峰、223反有功平、224反有功谷、231反无功、232反无功反向、133无功第一象限、134无功第二象限、135无功第三象限、136无功第四象限、331双向无功......）',
  `this_read` decimal(12,4) NULL COMMENT '本次示数：  本次抄表读数',
  `last_read` decimal(12,4) NULL COMMENT '上次示数：  最近一次正常结算时的抄表读数',
  `last_pq` bigint(15) NULL COMMENT '上次抄见电量：  上一次抄表的电量',
  `mr_pq` bigint(15) NULL COMMENT '抄见电量：  本次正常结算的装拆电量',
  `mr_digit` decimal(10,6) NULL COMMENT '抄见位数：  电能表抄表时的位数，01 4.0、02 4.1、03 4.2、04 5.0、05 5.1、06 5.2、07 6.0、08 6.1、09 6.2、10 12.3、11 16.2、12 5.3等',
  `last_mr_date` datetime NULL COMMENT '上次抄表日期：  上一次抄表的抄表日期',
  `mr_date` datetime NULL COMMENT '抄表日期：  上一次抄表的抄表日期',
  `excp_handle_code` varchar(8) NULL COMMENT '示数异常处理：  01过零、02倒转、03正常......',
  `ir_remark` varchar(256) NULL COMMENT '装拆说明：  01安装、02拆除、03虚拆......',
  `t_factor` decimal(10,2) NULL COMMENT '综合倍率：  电能表综合倍率=电能表自身倍率*同一计量点下电流互感器的倍率*同一计量点下电压互感器的倍率',
  `read_source` varchar(8) NULL COMMENT '拆回示数来源：01营销录入、02验码台读取、03验码台录入',
  `meter_read_mode` varchar(8) NULL COMMENT '抄读方式：1红外,2手工,3 485',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_meter_scheme_arc` (
  `id` bigint(20) NOT NULL COMMENT '电能表方案标识：  本实体记录的唯一标识号',
  `meter_id` bigint(20) NULL COMMENT '电能表标识：  电能表的唯一标识',
  `sort_code` varchar(8) NULL COMMENT '类别：  01有功表、02无功表、03多功能表、04复费率表、05需量表、06预付费表等',
  `chg_desc` varchar(8) NULL COMMENT '变更说明：  01新装、02换取、03保留、04拆除......',
  `bar_code` varchar(32) NULL COMMENT '条形码：  条形码',
  `made_no` varchar(32) NULL COMMENT '出厂编号：  电能表的出厂编号',
  `made_date` varchar(20) NULL COMMENT '出厂日期',
  `type_code` varchar(8) NULL COMMENT '类型：  01单相感应式电能表(862型等)、02单相感应式亚长寿命电能表、03单相感应式长寿命电能表、04单相电子式电能表、05三相电子式多功能电能表等',
  `fault_type_code` varchar(8) NULL COMMENT '故障类型：  引用国家电网公司营销管理代码类集:5110.88电能表故障类型分类与代码（01电能表死机、02电能表电气机械故障、03电能表电池故障......）',
  `wiring_mode` varchar(8) NULL COMMENT '接线方式：  01单相、02三相三线、03三相四线......',
  `accuracy_code` varchar(8) NULL COMMENT '准确度等级：  引用国家电网公司营销管理代码类集:5110.79电能表准确度等级分类与代码（01 1.0、02 2.0、03 3.0......）',
  `volt_code` varchar(8) NULL COMMENT '电压：  01 220V、02 3x380V、03 3x380/220V、04 3x100V、05 3x57.7/100V......',
  `current_code` varchar(8) NULL COMMENT '电流：  引用国家电网公司营销管理代码类集:5110.83电能表标定电流分类与代码（01 1(10)A、02 2A、03 3A......）',
  `dev_sort_code` varchar(8) NULL COMMENT '计量装置分类：  引用国家电网公司营销管理代码类集:5110.32电能计量装置分类与代码（1Ⅰ类计量装置、2Ⅱ类计量装置、3Ⅲ类计量装置、4Ⅳ类计量装置、5Ⅴ类计量装置......）',
  `ref_meter_flag` varchar(8) NULL COMMENT '参考表标志：  考核表标志：01是、02否',
  `ref_meter_id` bigint(20) NULL COMMENT '参考表标识：  存放参考表对应的主电能表标识',
  `t_factor` decimal(10,2) NULL COMMENT '综合倍率：  电能表综合倍率=电能表自身倍率*同一计量点下电流互感器的倍率*同一计量点下电压互感器的倍率',
  `validate_code` varchar(32) NULL COMMENT '集抄验证码：  用于集抄时的验证码',
  `reset_flag` varchar(8) NULL COMMENT '旧表清零标志：  01是、02否',
  `remain_pq` bigint(16) NULL COMMENT '旧表剩余电量：  旧卡表剩余电量',
  `preset_pq` bigint(16) NULL COMMENT '新表预置电量：  新卡表预置电量',
  `sim_card_no` varchar(96) NULL COMMENT '运行电能表对应的sim卡号',
  `module_no` varchar(96) NULL COMMENT '模块编号',
  `comm_mode` varchar(8) NULL COMMENT '通讯方式：485、gprs、红外……',
  `comm_no` varchar(8) NULL COMMENT '通讯规约：645……',
  `disp_mode` varchar(8) NULL COMMENT '显示方式：液晶、计度器、数码管',
  `meter_close_mode` varchar(8) NULL COMMENT '卡表跳闸方式：资产基本属性。内跳、外跳',
  `rp_pre_level_code` varchar(11) NULL COMMENT '无功准确度等级',
  `wiring_phase` varchar(8) NULL COMMENT '接线相别',
  `carr_freq` varchar(8) NULL COMMENT '载波中心频率：载波中心频率',
  `carrier_wave_chip_manufacturer` varchar(32) NULL COMMENT '载波芯片厂商',
  `carrier_wave_freq_scope` varchar(32) NULL COMMENT '载波频率范围',
  `carrier_wave_type` varchar(32) NULL COMMENT '载波类型',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人',
  `carrier_wave_center_freq` varchar(32) NULL COMMENT '载波中心频点',
  `comm_factory` varchar(8) NULL COMMENT '通信模块厂家 对应codetype=meterCommunicationFactory',
  `comm_model_code` varchar(8) NULL COMMENT '通信模块型号 对应codetype=meterCommunicationModel',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_mp_meter_rela_schm_arc` (
  `id` bigint(20) NOT NULL COMMENT '电能表计量点关系标识：  本实体记录的唯一标识号',
  `mp_scheme_id` bigint(20) NULL COMMENT '计量点方案标识：  本实体记录的唯一标识号',
  `meter_scheme_id` bigint(20) NULL COMMENT '电能表方案标识：  本实体记录的唯一标识号',
  `chg_desc` varchar(8) NULL COMMENT '变更说明：  01新增、02取消......',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_s_mp_scheme_arc` (
  `id` bigint(20) NOT NULL COMMENT '计量点方案标识：  本实体记录的唯一标识号',
  `abr_id` bigint(20) NULL COMMENT '计量点关系方案标识：  本实体记录的唯一标识，产生规则为流水号',
  `mp_app_id` bigint(20) NULL COMMENT '计量点申请信息标识：  本实体记录的唯一标识号',
  `mp_id` bigint(20) NULL COMMENT '计量点标识：  计量点的唯一标识编号',
  `mp_name` varchar(256) NULL COMMENT '计量点名称：  计量点名称',
  `mp_addr` varchar(256) NULL COMMENT '计量点地址：  计量点地址',
  `type_code` varchar(8) NULL COMMENT '计量点分类：  01用电客户、02关口等',
  `mp_attr_code` varchar(8) NULL COMMENT '计量点性质：  01结算、02考核等',
  `usage_type_code` varchar(8) NULL COMMENT '主用途类型：  定义计量点的主要用途，引用国家电网公司营销管理代码类集:5110.19电能计量点类型分类与代码（01售电侧结算、02台区供电考核、03线路供电考核、04指标分析、05趸售供电关口、06地市供电关口、07省级供电关口、08跨省输电关口、09跨区输电关口、10跨国输电关口、11发电上网关口......）',
  `line_id` bigint(20) NULL COMMENT '线路标识：  线路的系统内部唯一标识',
  `tg_id` bigint(20) NULL COMMENT '台区标识：  台区的系统内部唯一标识',
  `side_code` varchar(8) NULL COMMENT '计量点所属侧：  标明计量点所属的具体位置，包括：01变电站内、02变电站外、03高压侧、04低压侧等',
  `wiring_mode` varchar(8) NULL COMMENT '接线方式：  引用国家电网公司营销管理代码类集:5110.84电能表接线方式分类与代码（1单相、2三相三线、3三相四线）',
  `meas_mode` varchar(8) NULL COMMENT '计量方式：  引用国家电网公司营销管理代码类集:5110.33电能计量方式代码（1高供高计、2高供低计、3低供低计）',
  `switch_no` varchar(32) NULL COMMENT '开关编号：  标明计量点所属的开关编号',
  `exchg_type_code` varchar(8) NULL COMMENT '电量交换点分类：  01发电企业、02区域电网、03省级企业、04地市企业、05趸售单位等',
  `md_type_code` varchar(8) NULL COMMENT '电能计量装置分类：  引用国家电网公司营销管理代码类集:5110.32电能计量装置分类与代码（1Ⅰ类计量装置、2Ⅱ类计量装置、3Ⅲ类计量装置、4Ⅳ类计量装置、5Ⅴ类计量装置......）',
  `container_flag` varchar(32) NULL COMMENT '是否配设备容器：  是否配设备容器（计量箱、计量柜、计量屛等），01是、02否',
  `container_id` bigint(20) NULL COMMENT '设备容器标识：  计量箱、计量柜、计量屛的设备编号，取自营销设备域',
  `lc_flag` varchar(8) NULL COMMENT '是否安装负控：  是否安装负控设备，01是、02否',
  `lc_addr_code` varchar(32) NULL COMMENT '负控地址码：  负控地址码',
  `mr_sect_no` varchar(32) NULL COMMENT '抄表段编号：  标明计量点所属的抄表段编号',
  `mr_sn` decimal(11,0) NULL COMMENT '定义计量点的抄表顺序',
  `mp_sect_no` varchar(16) NULL COMMENT '计量段编号：  标明计量点所属的计量管理段编号',
  `mp_sn` decimal(11,0) NULL COMMENT '定义计量点的计量工作管理顺序',
  `meter_loc` varchar(256) NULL COMMENT '装表位置：  计量点的电能表安装位置',
  `inst_cond_flag` varchar(8) NULL COMMENT '是否具备装表条件：  01是、02否',
  `chg_desc` varchar(8) NULL COMMENT '变更说明：  01新装、02停用、03撤销等',
  `volt_code` varchar(8) NULL COMMENT '电压等级：  标明计量点的电压等级，包括：01 10KV、02 110KV、03 220KV、04 35KV、05 220V、06 6KV、07 380V、08 500KV等',
  `cons_id` bigint(20) NULL COMMENT '用户标识：  用户标识',
  `calc_mode` varchar(8) NOT NULL COMMENT '电量计算方式代码：  计量点不具备装备条件，则计费时确定为是定量或者定比或按日协定
             引用国家电网公司营销管理代码类集:5110..21 电量计算方式代码，其值通常为实抄（装表计量）、定比、 定量、按日协定',
  `mp_level` decimal(5,0) NULL COMMENT '计量点级数：  用于描述计量点在客户计费计量点间的所处联接层次，客户的顶级计量点则计量点级数为1，次级计量点（业务上称为分表或子表）级数为2，依次类推',
  `fqr_value` decimal(14,6) NULL COMMENT '定量定比值：  定量定比值，与电量计算方式代码配合使用：计量点类型为定量、或按日协定时，此值为大于1的整数，计量点类型为定比时，此值为大于0的小于1的小数，计量点类型为实表时，此值无效，统一为0',
  `fr_deduct_flag` varchar(8) NULL COMMENT '定比扣减标志：  当定比比例定在主表和分表的电量差值时，定比抄见电量是定比值乘以主表和分表的电量差值，定比扣减标志用于描述计算该差值时是否需要扣除此计量点的抄见电量。其值为：是、否',
  `deduct_order` int(8) NULL COMMENT '执行顺序：  需求中下列情况不需要使用此属性值：
            主表下存在多个同级分表，主表扣减分表电量的扣减顺序为：
            1)	首先扣减被转供户的电量
            2)	其次扣减实抄分表电量
            3)	再次扣减定比定量电量
            此属性用于描述多个相同计量点类型的计量点运算顺序，例如多个定量值，则应指定定量间的顺序，计算主表的实际电量根据顺序扣除分计量点的电量。',
  `tl_share_flag` varchar(8) NULL COMMENT '变损分摊标志：  计量点是否分摊变压器损耗，当为否时，计量点不参与变损电量分摊.其值为：是、否',
  `ll_share_flag` varchar(8) NULL COMMENT '线损分摊标志：  计量点是否分摊线损，当为否时，计量点不参与专线线损电量分摊。其值为：是、否',
  `tl_bill_flag` varchar(8) NULL COMMENT '变损计费标志：  计量点分摊的变损是否计费，当计量点参与变损分摊但不计费时，实际是供电企业承担了这些计量点的分摊变损。其值为：是、否',
  `ll_bill_flag` varchar(8) NULL COMMENT '线损计费标志：  计量点分摊的线损是否计费，当计量点参与线损分摊但不计费时，实际是供电企业承担了这些计量点的分摊线损。其值为：是、否',
  `ll_calc_mode` varchar(8) NULL COMMENT '线损计算方式代码：  引用国家电网公司营销管理代码类集:5110.34 线损计算方式分类与代码
            与有功线损计算值配合使用,用于计量点，其值为：
            1	按定比
            2	按定量',
  `ap_ll_value` decimal(12,4) NULL COMMENT '有功线损计算值：  当计量点按定量或定比计算有功线损时，使用此属性。有功线损计算方式为定量时，则此值需为大于1的整数，为定比时此值为大于0小于1的小数，其他有功线损计算方式此值无效，统一填写0',
  `rp_ll_value` decimal(12,4) NULL COMMENT '无功线损计算值：  当计量点按定量或定比计算无功线损时，使用此属性。按定量计算则此值需为大于1的整数，按定比值时此值为大于0小于1的小数',
  `mp_cap` decimal(16,6) NULL COMMENT '计量点容量：  客户计量点的用电容量，通常用于客户总用电量为零时，则按照此容量值占应分摊计量点容量的比例进行分摊变损线损损耗',
  `ll_share_value` decimal(12,4) NULL COMMENT '线损分摊协议值：  当多个计量点分摊线损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的线损为总线损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `tl_share_value` decimal(12,4) NULL COMMENT '变损分摊协议值：  当多个计量点分摊线损时，无论是按指定量分摊或按比例分摊，以相关计量点的此值之和为分母，每个计量点分摊的变损为总变损电量乘以该计量点此值占全部参与分摊计量点此值之和的比例',
  `pt_ap_loss` decimal(16,0) NULL COMMENT 'PT有功加损：  对计量点加的PT有功损耗',
  `pt_rp_loss` decimal(16,0) NULL COMMENT 'PT无功加损：  对计量点加的PT无功损耗',
  `scheme_id` bigint(20) NULL COMMENT '用户电价方案标识：  用户电价方案的唯一标识，产生规则为流水号',
  `app_no` varchar(16) NULL COMMENT '申请编号',
  `earth_mode` varchar(8) NULL COMMENT '系统中性点接地方式:系统中性点接地方式。01：中性点直接接地，02：中性点经消弧线圈接地，03：中性点不接地',
  `mp_no` varchar(16) NULL COMMENT '计量点编号：  用户自己编写的编号，默认跟标识一致',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建人',
  `update_time` timestamp NOT NULL COMMENT '修改时间',
  `update_user` varchar(32) NULL COMMENT '修改人',
  `sp_id` bigint(20) NULL COMMENT '受电点编号',
  `poweroff_flag` varchar(8) NULL COMMENT '针对含有多个计量点的费控用户可对需要保电的计量点设置不可停电，默认都可停电，非费控用户可不填写此字段，0否、1是；如果该用户可停电的计量点都已停电，此费控用户状态为“停电”。',
  `meter_loc_coordinates` varchar(256) NULL COMMENT '装表位置坐标',
  `phase_code` varchar(8) NULL COMMENT '接入相别',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_st_message_template` (
  `id` varchar(32) NOT NULL COMMENT '本实体记录的唯一标识',
  `code` varchar(32) NULL COMMENT '消息模板的编码',
  `org_no` varchar(32) NULL COMMENT '组织机构编码',
  `name` varchar(32) NULL COMMENT '消息模板的名字',
  `groovy_code` varchar(50) NULL COMMENT '动态规则编码，获取模板参数使用',
  `content` varchar(256) NULL COMMENT '模板内容，根据占位符的替换形成真正的消息',
  `type_code` varchar(48) NULL COMMENT '分类标识，用于定位在哪个分类下',
  `status` tinyint(4) NULL COMMENT '状态：0：未启用，1：启用',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `priority` int(11) NULL COMMENT '优先级 数字越小优先级越高',
  `param_mapping` varchar(500) NULL COMMENT '短信参数映射关系',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_st_sms_send_record` (
  `id` varchar(32) NOT NULL COMMENT '主键id',
  `sms_phone` varchar(11) NULL COMMENT '发送的手机号',
  `sms_content` varchar(4000) NULL COMMENT '发送短信内容',
  `send_status` char(2) NULL COMMENT '00代表发送成功 01代表处理中 02代表调用短信接口失败 -1代表发送失败',
  `reponse_msg` varchar(2000) NULL COMMENT '发送返回信息',
  `sms_key` varchar(500) NULL COMMENT '短信返回标识',
  `org_no` varchar(16) NULL COMMENT '组织机构编码',
  `template_code` varchar(255) NULL COMMENT '短信模板编码',
  `sms_params` varchar(4000) NULL COMMENT '短信模板组装需要的参数',
  `create_time` timestamp NOT NULL COMMENT '创建时间',
  `create_user` varchar(32) NULL COMMENT '创建用户',
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL COMMENT '更新用户',
  `generate_time` datetime NULL COMMENT '短信生成时间',
  `send_time` datetime NULL COMMENT '短信发送时间',
  `rela_id` varchar(32) NULL COMMENT '关联id',
  `send_channel` varchar(255) NULL COMMENT '发送渠道',
  `is_send` tinyint(4) NULL COMMENT '规则定义是否发送，规则打开时，定时任务读取发送 0:不发送 1:发送',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_t_deal_delivery_pq` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录外部唯一标识，产生规则为流水号',
  `calc_id` bigint(20) NULL COMMENT '标识为一笔电费',
  `cons_id` bigint(20) NULL COMMENT '用户标识',
  `cons_no` varchar(32) NULL COMMENT '用电客户编号',
  `ym` varchar(6) NULL COMMENT '交易年月，如200801',
  `delivery_pq` bigint(16) NULL COMMENT '交割电量',
  `org_no` varchar(32) NULL COMMENT '一般是用户的直接供电管理单位，也可以是大客户管理中心等由于管理原因产生的客户管理单位',
  `app_no` varchar(16) NULL COMMENT '申请编号',
  `market_user_no` varchar(32) NULL COMMENT '市场化客户编号',
  `cons_market_type` varchar(8) NULL COMMENT '用户市场化类型(01参与市场化直接交易；02市场化代理零售。默认为01)',
  `company_no` bigint(20) NULL COMMENT '代理售电公司编号',
  `report_status` varchar(8) NULL COMMENT '状态:01已上报02未上报00作废',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL,
  `deal_Cons_Type` varchar(32) NULL COMMENT '直接交易用户类型',
  `sec_id` varchar(32) NULL COMMENT '交易id',
  `mp_id` bigint(20) NULL COMMENT '计量点id',
  `pq_ym` varchar(8) NULL COMMENT '电量年月',
  `prc_ts_code` varchar(8) NULL COMMENT '电价时段代码，包括：01尖峰、02锋、03平、04谷、05脊谷''',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `m_t_deal_volume` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录外部唯一标识，产生规则为流水号',
  `ym` varchar(6) NULL COMMENT '交易发生的实际年月',
  `contract_batch` varchar(32) NULL COMMENT '合同批次',
  `contract_liquidation` varchar(32) NULL COMMENT '合同清算性质',
  `gen_elec_id` bigint(20) NULL COMMENT '发电单元ID',
  `gen_elec_name` varchar(128) NULL COMMENT '发电单元名称',
  `gen_elec_region` varchar(32) NULL COMMENT '发电所属地区',
  `pq` bigint(16) NULL COMMENT '成交电量',
  `prc` double(16,6) NULL COMMENT '成交电价',
  `org_no` varchar(32) NULL COMMENT '所属供电公司',
  `sec_name` varchar(128) NULL COMMENT '代理售电公司名称',
  `sec_id` bigint(20) NULL COMMENT '代理售电公司',
  `market_user_no` varchar(40) NULL COMMENT '市场化客户编号',
  `market_user_name` varchar(255) NULL COMMENT '市场化用户名称',
  `use_elec_region` varchar(32) NULL COMMENT '用电所属地区',
  `volt_code` varchar(32) NULL COMMENT '电压等级',
  `line_loss_rate` varchar(32) NULL COMMENT '线损率',
  `deal_type` varchar(6) NULL COMMENT '交易类型',
  `contract_pq` bigint(16) NULL COMMENT '合同（代理）电量',
  `contract_prc` double(16,6) NULL COMMENT '合同（代理）电价',
  `real_trans_pq` bigint(16) NULL COMMENT '实际结算交易电量',
  `status` varchar(8) NULL COMMENT '清算标志，0或空为未清算，1:已清算',
  `create_time` timestamp NOT NULL,
  `create_user` varchar(32) NULL,
  `update_time` timestamp NOT NULL COMMENT '更新时间',
  `update_user` varchar(32) NULL,
  `purch_deal_unit` varchar(255) NULL COMMENT '购方交易单元',
  `spot_exam_user` varchar(255) NULL COMMENT '是否现货试结算用户',
  `prefecture` varchar(255) NULL COMMENT '辖区',
  `cons_no` varchar(255) NULL COMMENT '用户编号',
  `market_type` varchar(8) NULL COMMENT '01市场化直接交易用户02市场化零售交易用户',
  `agreement_type` varchar(2) NULL COMMENT '协议编码',
  `agreement_name` varchar(36) NULL COMMENT '协议注释',
  `over_prc` double(16,6) NULL COMMENT '超用电价',
  `price1` double(16,6) NULL COMMENT '对新兴用户:字段price1是110及以下的电价，prc220kv电价',
  `price_type` varchar(255) NULL COMMENT '定价类型（包含：1.5倍代理购电价；其他；分时定价）',
  `dev_check_amt` double(18,2) NULL COMMENT '偏差考核电费',
  `social_credit_code` varchar(64) NULL COMMENT '统一社会信用代码',
  `ts_flag` int(11) NULL COMMENT '分时标志',
  `mr_status_code` varchar(8) NULL COMMENT '抄表状态，已抄、未抄。',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `t_dictitem` (
  `id` varchar(32) NOT NULL,
  `create_time` datetime NULL,
  `create_user` varchar(32) NULL,
  `update_time` datetime NULL,
  `update_user` varchar(32) NULL,
  `item_code` varchar(32) NULL,
  `item_name` varchar(32) NULL,
  `dict_id` varchar(32) NULL,
  `editable` bit(1) NULL,
  `remark` longtext NULL,
  `content1` varchar(500) NULL COMMENT '扩展字段1',
  `content2` varchar(500) NULL COMMENT '扩展字段2',
  `content3` varchar(500) NULL COMMENT '扩展字段3',
  `content4` varchar(500) NULL COMMENT '扩展字段4',
  `org_no` varchar(32) NULL COMMENT '代码所属单位',
  `serialnumber` int(11) NOT NULL COMMENT '顺序',
  `dict_code` varchar(32) NOT NULL COMMENT '字典编号,上级分类标识',
  `code_type` varchar(32) NULL,
  `item_id` varchar(32) NULL,
  `take_effect_flag` tinyint(1) NULL COMMENT '生效标识 1生效 0未生效',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
