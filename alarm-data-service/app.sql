-- ----------------------------
-- 1. 创建报警与数据服务数据库
-- ----------------------------
DROP DATABASE IF EXISTS `alarm_data_service`;
CREATE DATABASE `alarm_data_service` 
  DEFAULT CHARACTER SET utf8mb4 
  DEFAULT COLLATE utf8mb4_unicode_ci;

-- ----------------------------
-- 2. 切换到该数据库
-- ----------------------------
USE `alarm_data_service`;

-- ----------------------------
-- 3. 创建报警记录表
-- ----------------------------
DROP TABLE IF EXISTS `alarm_records`;
CREATE TABLE `alarm_records` (
  `alarm_id` bigint NOT NULL AUTO_INCREMENT,
  `device_id` varchar(64) NOT NULL,
  `fault_type` varchar(32) NOT NULL,
  `fault_level` tinyint NOT NULL,
  `alarm_time` datetime NOT NULL,
  `is_read` tinyint DEFAULT 0,
  `is_handled` tinyint DEFAULT 0,
  `handle_note` text,
  `handle_time` datetime DEFAULT NULL,
  `notify_status` tinyint DEFAULT 0,
  `notify_target` varchar(256) DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`alarm_id`),
  KEY `idx_alarm_time` (`alarm_time`),
  KEY `idx_device_id` (`device_id`),
  KEY `idx_fault_level_status` (`fault_level`, `is_handled`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------
-- 4. 创建传感器数据快照表
-- ----------------------------
DROP TABLE IF EXISTS `sensor_data_snapshots`;
CREATE TABLE `sensor_data_snapshots` (
  `snapshot_id` bigint NOT NULL AUTO_INCREMENT,
  `device_id` varchar(64) NOT NULL,
  `sensor_type` varchar(32) NOT NULL,
  `sensor_value` decimal(10,2) NOT NULL,
  `unit` varchar(16) NOT NULL,
  `record_time` datetime NOT NULL,
  `is_abnormal` tinyint DEFAULT 0,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`snapshot_id`),
  KEY `idx_device_time` (`device_id`, `record_time`),
  KEY `idx_sensor_type` (`sensor_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------
-- 5. 创建导出任务表
-- ----------------------------
DROP TABLE IF EXISTS `export_tasks`;
CREATE TABLE `export_tasks` (
  `task_id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `export_type` varchar(16) NOT NULL,
  `file_format` varchar(8) NOT NULL,
  `time_range_start` datetime NOT NULL,
  `time_range_end` datetime NOT NULL,
  `status` tinyint DEFAULT 0,
  `file_url` varchar(512) DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `completed_at` datetime DEFAULT NULL,
  PRIMARY KEY (`task_id`),
  KEY `idx_user_status` (`user_id`, `status`),
  KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- 确认数据库存在
SHOW DATABASES LIKE 'alarm_data_service';

-- 确认表存在
USE alarm_data_service;
SHOW TABLES;

-- 查看alarm_records表中所有数据
SELECT * FROM alarm_records;

-- 查看传感器数据快照表所有数据
SELECT * FROM sensor_data_snapshots;

-- 查看导出任务表所有数据
SELECT * FROM export_tasks;