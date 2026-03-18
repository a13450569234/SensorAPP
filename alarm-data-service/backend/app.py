from flask import Flask, request, jsonify
from flask_restful import Api, Resource
from flask_cors import CORS
from config import get_db_connection
import pymysql
import threading
import time
import os
from datetime import datetime
import xlsxwriter
import csv

from flask import Flask
from flask_restx import Api, Resource, fields
from flask_cors import CORS

# 初始化Flask应用
app = Flask(__name__)
# 关键：配置Swagger文档路径为 /api/docs/
api = Api(
    app,
    version='1.0',          # 文档版本
    title='报警与数据服务模块接口文档',  # 文档标题
    description='基于Vue+Axios+Flask+SQL的接口实现（适配/api/docs/路径）',  # 文档描述
    doc='/api/docs/',       # ✅ 核心：Swagger文档访问路径（匹配你能访问的地址）
    prefix='/api',          # 接口前缀（保证/api/alarms等接口路径不变）
    default='alarm',        # 默认标签
    default_label='报警相关接口'
)
# 跨域配置（必须包含/api/docs/路径，否则前端访问文档会跨域）
CORS(app, resources={
    r"/api/*": {"origins": "*"},
    r"/api/docs/*": {"origins": "*"}  # 单独放行文档路径的跨域
})

# 后续接口逻辑无需修改，只需按flask-restx规范装饰即可
# -------------------------- 报警相关接口 --------------------------
class AlarmList(Resource):
    # 1. 新增报警（POST /api/alarms）
    def post(self):
        try:
            data = request.get_json()
            # 必传参数校验
            required = ["device_id", "fault_type", "fault_level", "alarm_time"]
            for key in required:
                if not data.get(key):
                    return response(400, f"参数{key}不能为空")
            # 数据库操作
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            sql = """
            INSERT INTO alarm_records (device_id, fault_type, fault_level, alarm_time, notify_target)
            VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                data["device_id"], data["fault_type"], data["fault_level"],
                data["alarm_time"], data.get("notify_target", None)
            ))
            alarm_id = cursor.lastrowid
            cursor.close()
            conn.close()
            return response(data={"alarm_id": alarm_id})
        except Exception as e:
            return response(400, f"新增报警失败：{str(e)}")

    # 2. 分页查询报警记录（GET /api/alarms）
    def get(self):
        try:
            # 获取查询参数
            params = request.args
            device_id = params.get("device_id")
            fault_level = params.get("fault_level")
            is_handled = params.get("is_handled")
            start_time = params.get("start_time")
            end_time = params.get("end_time")
            page = int(params.get("page", 1))
            size = int(params.get("size", 20))
            offset = (page - 1) * size

            # 拼接查询条件
            sql_where = "1=1"
            sql_params = []
            if device_id:
                sql_where += " AND device_id = %s"
                sql_params.append(device_id)
            if fault_level:
                sql_where += " AND fault_level = %s"
                sql_params.append(fault_level)
            if is_handled:
                sql_where += " AND is_handled = %s"
                sql_params.append(is_handled)
            if start_time:
                sql_where += " AND alarm_time >= %s"
                sql_params.append(start_time)
            if end_time:
                sql_where += " AND alarm_time <= %s"
                sql_params.append(end_time)

            # 查询数据和总条数
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            # 查列表
            sql = f"""
            SELECT alarm_id, device_id, fault_type, fault_level, alarm_time, is_read, is_handled, notify_status, notify_target
            FROM alarm_records WHERE {sql_where} ORDER BY alarm_time DESC LIMIT %s, %s
            """
            cursor.execute(sql, sql_params + [offset, size])
            data_list = cursor.fetchall()
            # 查总条数
            sql_count = f"SELECT COUNT(*) AS total FROM alarm_records WHERE {sql_where}"
            cursor.execute(sql_count, sql_params)
            total = cursor.fetchone()["total"]
            pages = (total + size - 1) // size  # 总页数
            cursor.close()
            conn.close()
            return response(data={"total": total, "pages": pages, "list": data_list})
        except Exception as e:
            return response(400, f"查询报警失败：{str(e)}")

class AlarmDetail(Resource):
    # 5. 查询单条报警详情（GET /api/alarms/<alarm_id>）
    def get(self, alarm_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            sql = "SELECT * FROM alarm_records WHERE alarm_id = %s"
            cursor.execute(sql, (alarm_id,))
            alarm = cursor.fetchone()
            cursor.close()
            conn.close()
            if not alarm:
                return response(404, "报警记录不存在")
            return response(data=alarm)
        except Exception as e:
            return response(400, f"查询报警详情失败：{str(e)}")

class AlarmRead(Resource):
    # 3. 标记报警为已读（PUT /api/alarms/<alarm_id>/read）
    def put(self, alarm_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # 校验报警是否存在
            cursor.execute("SELECT * FROM alarm_records WHERE alarm_id = %s", (alarm_id,))
            if not cursor.fetchone():
                cursor.close()
                conn.close()
                return response(404, "报警记录不存在")
            # 更新已读状态
            sql = "UPDATE alarm_records SET is_read = 1 WHERE alarm_id = %s"
            cursor.execute(sql, (alarm_id,))
            cursor.close()
            conn.close()
            return response()
        except Exception as e:
            return response(400, f"标记已读失败：{str(e)}")

class AlarmHandle(Resource):
    # 4. 更新报警处理状态（PUT /api/alarms/<alarm_id>/handle）
    def put(self, alarm_id):
        try:
            data = request.get_json()
            if "is_handled" not in data:
                return response(400, "处理状态is_handled不能为空")
            # 处理时间默认取当前时间
            handle_time = data.get("handle_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            conn = get_db_connection()
            cursor = conn.cursor()
            # 校验报警是否存在
            cursor.execute("SELECT * FROM alarm_records WHERE alarm_id = %s", (alarm_id,))
            if not cursor.fetchone():
                cursor.close()
                conn.close()
                return response(404, "报警记录不存在")
            # 更新处理状态
            sql = """
            UPDATE alarm_records SET is_handled = %s, handle_note = %s, handle_time = %s
            WHERE alarm_id = %s
            """
            cursor.execute(sql, (
                data["is_handled"], data.get("handle_note", None),
                handle_time, alarm_id
            ))
            cursor.close()
            conn.close()
            return response()
        except Exception as e:
            return response(400, f"更新处理状态失败：{str(e)}")

# -------------------------- 传感器数据相关接口 --------------------------
class SensorDataList(Resource):
    # 1. 新增传感器数据快照（POST /api/sensor-data）
    def post(self):
        try:
            data = request.get_json()
            # 必传参数校验
            required = ["device_id", "sensor_type", "sensor_value", "unit", "record_time"]
            for key in required:
                if not data.get(key):
                    return response(400, f"参数{key}不能为空")
            # 数据库操作
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            sql = """
            INSERT INTO sensor_data_snapshots (device_id, sensor_type, sensor_value, unit, record_time, is_abnormal)
            VALUES (%s, %s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                data["device_id"], data["sensor_type"], data["sensor_value"],
                data["unit"], data["record_time"], data.get("is_abnormal", 0)
            ))
            snapshot_id = cursor.lastrowid
            cursor.close()
            conn.close()
            return response(data={"snapshot_id": snapshot_id})
        except Exception as e:
            return response(400, f"新增传感器数据失败：{str(e)}")

    # 2. 分页查询传感器数据（GET /api/sensor-data）
    def get(self):
        try:
            params = request.args
            # 必传参数校验
            device_id = params.get("device_id")
            if not device_id:
                return response(400, "设备IDdevice_id不能为空")
            sensor_type = params.get("sensor_type")
            is_abnormal = params.get("is_abnormal")
            start_time = params.get("start_time")
            end_time = params.get("end_time")
            page = int(params.get("page", 1))
            size = int(params.get("size", 20))
            offset = (page - 1) * size

            # 拼接查询条件
            sql_where = "device_id = %s"
            sql_params = [device_id]
            if sensor_type:
                sql_where += " AND sensor_type = %s"
                sql_params.append(sensor_type)
            if is_abnormal:
                sql_where += " AND is_abnormal = %s"
                sql_params.append(is_abnormal)
            if start_time:
                sql_where += " AND record_time >= %s"
                sql_params.append(start_time)
            if end_time:
                sql_where += " AND record_time <= %s"
                sql_params.append(end_time)

            # 查询数据和总条数
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            # 查列表
            sql = f"""
            SELECT snapshot_id, device_id, sensor_type, sensor_value, unit, record_time, is_abnormal
            FROM sensor_data_snapshots WHERE {sql_where} ORDER BY record_time DESC LIMIT %s, %s
            """
            cursor.execute(sql, sql_params + [offset, size])
            data_list = cursor.fetchall()
            # 查总条数
            sql_count = f"SELECT COUNT(*) AS total FROM sensor_data_snapshots WHERE {sql_where}"
            cursor.execute(sql_count, sql_params)
            total = cursor.fetchone()["total"]
            pages = (total + size - 1) // size
            cursor.close()
            conn.close()
            return response(data={"total": total, "pages": pages, "list": data_list})
        except Exception as e:
            return response(400, f"查询传感器数据失败：{str(e)}")

class SensorRealtime(Resource):
    # 3. 获取设备实时传感器数据（GET /api/sensor-data/<device_id>/realtime）
    def get(self, device_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            # 按sensor_type分组，取最新一条数据
            sql = """
            SELECT s.* FROM sensor_data_snapshots s
            JOIN (
                SELECT sensor_type, MAX(record_time) AS latest_time
                FROM sensor_data_snapshots WHERE device_id = %s
                GROUP BY sensor_type
            ) t ON s.sensor_type = t.sensor_type AND s.record_time = t.latest_time
            WHERE s.device_id = %s
            """
            cursor.execute(sql, (device_id, device_id))
            sensors = cursor.fetchall()
            cursor.close()
            conn.close()
            return response(data={"device_id": device_id, "sensors": sensors})
        except Exception as e:
            return response(400, f"获取实时数据失败：{str(e)}")

# -------------------------- 导出任务相关接口 --------------------------
# 异步导出文件函数（独立线程执行）
def export_file_async(task_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        # 查询任务信息
        cursor.execute("SELECT * FROM export_tasks WHERE task_id = %s", (task_id,))
        task = cursor.fetchone()
        if not task:
            cursor.close()
            conn.close()
            return
        # 更新任务状态为「处理中」
        cursor.execute("UPDATE export_tasks SET status = 1 WHERE task_id = %s", (task_id,))
        # 创建导出目录
        export_dir = os.path.join(os.path.dirname(__file__), "exports")
        if not os.path.exists(export_dir):
            os.makedirs(export_dir)
        # 拼接文件名
        file_name = f"{task['export_type']}_{task_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{task['file_format'].lower()}"
        file_path = os.path.join(export_dir, file_name)
        file_url = f"http://127.0.0.1:5000/exports/{file_name}"

        # 根据导出类型查询数据
        export_type = task["export_type"]
        start_time = task["time_range_start"]
        end_time = task["time_range_end"]
        if export_type == "alarm_records":
            sql = "SELECT * FROM alarm_records WHERE alarm_time BETWEEN %s AND %s"
            cursor.execute(sql, (start_time, end_time))
            data = cursor.fetchall()
            headers = ["alarm_id", "device_id", "fault_type", "fault_level", "alarm_time", "is_read", "is_handled"]
        elif export_type == "sensor_data":
            sql = "SELECT * FROM sensor_data_snapshots WHERE record_time BETWEEN %s AND %s"
            cursor.execute(sql, (start_time, end_time))
            data = cursor.fetchall()
            headers = ["snapshot_id", "device_id", "sensor_type", "sensor_value", "unit", "record_time", "is_abnormal"]
        else:
            raise Exception("导出类型不支持")

        # 生成文件（Excel/CSV）
        if task["file_format"].lower() == "excel":
            workbook = xlsxwriter.Workbook(file_path)
            worksheet = workbook.add_worksheet()
            # 写入表头
            for col, header in enumerate(headers):
                worksheet.write(0, col, header)
            # 写入数据
            for row, row_data in enumerate(data, 1):
                for col, header in enumerate(headers):
                    worksheet.write(row, col, row_data.get(header, ""))
            workbook.close()
        elif task["file_format"].lower() == "csv":
            with open(file_path, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=headers)
                writer.writeheader()
                writer.writerows(data)

        # 更新任务状态为「已完成」，写入文件地址和完成时间
        completed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""
        UPDATE export_tasks SET status = 2, file_url = %s, completed_at = %s WHERE task_id = %s
        """, (file_url, completed_at, task_id))
        cursor.close()
        conn.close()
    except Exception as e:
        # 异常时更新任务状态为「失败」
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE export_tasks SET status = 3 WHERE task_id = %s", (task_id,))
        cursor.close()
        conn.close()
        print(f"导出失败：{str(e)}")

class ExportTaskList(Resource):
    # 1. 创建导出任务（POST /api/export-tasks）
    def post(self):
        try:
            data = request.get_json()
            # 必传参数校验
            required = ["user_id", "export_type", "file_format", "time_range_start", "time_range_end"]
            for key in required:
                if not data.get(key):
                    return response(400, f"参数{key}不能为空")
            # 校验导出类型和格式
            if data["export_type"] not in ["alarm_records", "sensor_data"]:
                return response(400, "导出类型仅支持alarm_records/sensor_data")
            if data["file_format"] not in ["Excel", "CSV"]:
                return response(400, "文件格式仅支持Excel/CSV")
            # 数据库操作
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            sql = """
            INSERT INTO export_tasks (user_id, export_type, file_format, time_range_start, time_range_end)
            VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                data["user_id"], data["export_type"], data["file_format"],
                data["time_range_start"], data["time_range_end"]
            ))
            task_id = cursor.lastrowid
            cursor.close()
            conn.close()
            # 异步执行导出任务
            threading.Thread(target=export_file_async, args=(task_id,)).start()
            return response(data={"task_id": task_id})
        except Exception as e:
            return response(400, f"创建导出任务失败：{str(e)}")

    # 3. 查询当前用户的导出任务列表（GET /api/export-tasks）
    def get(self):
        try:
            params = request.args
            # 必传参数校验
            user_id = params.get("user_id")
            if not user_id:
                return response(400, "用户IDuser_id不能为空")
            status = params.get("status")
            page = int(params.get("page", 1))
            size = int(params.get("size", 10))
            offset = (page - 1) * size

            # 拼接查询条件
            sql_where = "user_id = %s"
            sql_params = [user_id]
            if status:
                sql_where += " AND status = %s"
                sql_params.append(status)

            # 查询数据和总条数
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            # 查列表
            sql = f"""
            SELECT * FROM export_tasks WHERE {sql_where} ORDER BY created_at DESC LIMIT %s, %s
            """
            cursor.execute(sql, sql_params + [offset, size])
            data_list = cursor.fetchall()
            # 查总条数
            sql_count = f"SELECT COUNT(*) AS total FROM export_tasks WHERE {sql_where}"
            cursor.execute(sql_count, sql_params)
            total = cursor.fetchone()["total"]
            pages = (total + size - 1) // size
            cursor.close()
            conn.close()
            return response(data={"total": total, "pages": pages, "list": data_list})
        except Exception as e:
            return response(400, f"查询导出任务失败：{str(e)}")

class ExportTaskDetail(Resource):
    # 2. 查询导出任务状态/结果（GET /api/export-tasks/<task_id>）
    def get(self, task_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            sql = "SELECT * FROM export_tasks WHERE task_id = %s"
            cursor.execute(sql, (task_id,))
            task = cursor.fetchone()
            cursor.close()
            conn.close()
            if not task:
                return response(404, "导出任务不存在")
            return response(data=task)
        except Exception as e:
            return response(400, f"查询导出任务失败：{str(e)}")

# -------------------------- 注册路由 --------------------------
# 报警路由
api.add_resource(AlarmList, "/api/alarms")
api.add_resource(AlarmDetail, "/api/alarms/<int:alarm_id>")
api.add_resource(AlarmRead, "/api/alarms/<int:alarm_id>/read")
api.add_resource(AlarmHandle, "/api/alarms/<int:alarm_id>/handle")
# 传感器路由
api.add_resource(SensorDataList, "/api/sensor-data")
api.add_resource(SensorRealtime, "/api/sensor-data/<string:device_id>/realtime")
# 导出路由
api.add_resource(ExportTaskList, "/api/export-tasks")
api.add_resource(ExportTaskDetail, "/api/export-tasks/<int:task_id>")
# 静态文件路由：提供导出文件下载
app.static_folder = "exports"
app.add_url_rule("/exports/<path:filename>", "exports", app.send_static_file)

# 启动应用
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)