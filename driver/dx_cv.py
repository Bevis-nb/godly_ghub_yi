  # -*- coding: utf-8 -*-
import ctypes,cv2,numpy as np
import os
from io import BytesIO
import mss
import ctypes
from driver.English_typemod import KMLJ
class CV:
    def __init__(self, path=None, img=None , windowName = "img" ):
        self.min_val = None  # 最小匹配
        self.max_val = None  # 最大相似度
        self.min_loc = None  # 最差匹配坐标
        self.max_loc = None  # 最佳匹配坐标
        self.轮廓列表 = None
        self.windowName = windowName
        class HSV颜色范围:
            保留所有颜色=[[0, 0, 0], [180, 255, 255]]
            保留黑色= [[0, 0, 0], [180, 255, 46]]
            保留灰色=[[0, 0, 46], [180, 43, 220]]
            保留白色= [[0, 0, 221], [180, 30, 255]],
            保留红色1=[[0, 43, 46], [10, 255, 255]]
            保留红色2=[[156, 43, 46], [180, 255, 255]]
            保留橙色=[[11, 43, 46], [25, 255, 255]]
            保留黄色=[[26, 0, 0], [34, 255, 255]]
            保留绿色=[[35, 43, 46], [77, 255, 255]]
            保留青色=[[78, 43, 46], [99, 255, 255]]
            保留蓝色=[[100, 43, 46], [124, 255, 255]]
            保留紫色= [[125, 43, 46], [155, 255, 255]]
        self.HSV颜色范围 = HSV颜色范围
        if path:
            if self.__is_chinese(path):
                self.img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), -1)  # 避免路径有中文
                print("路径存在中文")
            else:
                self.img = cv2.imread(path)
                print("路径不存在中文")
        elif not None is img:
            self.img = img
            print("有numpy格式的图片")
        # else:
        #     raise ValueError("必须填写图片路径或者numpy格式的图片")

    # 判断字符串是否有汉字
    def __is_chinese(self, string):
        """
        检查整个字符串是否包含中文
        :param string: 需要检查的字符串
        :return: bool
        """
        for ch in string:
            if u'\u4e00' <= ch <= u'\u9fff':
                return True
        return False

    # 颜色格式ffffff-303030 转cv格式遮罩范围(100,100,100),(255,255,255)
    def __color_to_range(self,ps):
        if len(ps) < 6 or ps.find('-') == -1:
            return None, None
        c, weight = ps.split("-")
        color = int(c[:2], 16), int(c[2:4], 16), int(c[4:], 16)
        weight = int(weight[:2], 16), int(weight[2:4], 16), int(weight[4:], 16)
        lower = tuple(map(lambda c, w: max(0, c - w), color, weight))
        upper = tuple(map(lambda c, w: min(c + w, 255), color, weight))
        return lower, upper

    def 获取通道数(self,img):
        if not None is img:
            self.img = img
        if len(self.img.shape)==2:
            return 1
        else:
            self.img.shape[2]

    def 显示图像(self,img=None,name=None):
        print(self.img)
        if name is None:
            name = self.windowName
        if not img is None:
            cv2.imshow(name, img)
        else:
            cv2.imshow(name,self.img)
        cv2.waitKey()
        cv2.destroyAllWindows()

        return self
    
    def 显示视频(self,img=None,name=None):
        if name is None:
            name = self.windowName
        if not img is None:
            cv2.imshow(name, img)
        else:
            cv2.imshow(name,self.img)

        return self

    def 保存图像(self,保存路径,img=None):
        hz = os.path.splitext(保存路径)[1]
        if img is None:
            img = self.img
        success, encoded_img = cv2.imencode(hz, img)
        if success:
            encoded_img.tofile(保存路径)  # 支持中文路径
    def 二值化(self, min=0, max=255):
        if len(self.img.shape) > 2:
            self.img = self.灰度().img
        ret, self.img = cv2.threshold(self.img, min, max, 0)  # 二值化
        return self

    def 模板匹配(self, img1=None,img2=None,xsd=0.5,func=0):
        func_dict = {
            0: cv2.TM_CCOEFF_NORMED,  # （相关系数匹配法）
            1: cv2.TM_CCOEFF,  # （系数匹配法）
            2: cv2.TM_CCORR,  # （相关匹配法）
            3: cv2.TM_CCORR_NORMED,  # （归一化相关匹配法）
            4: cv2.TM_SQDIFF,  # （平方差匹配法）
            5: cv2.TM_SQDIFF_NORMED  # （归一化平方差匹配法）
        }
        if img1 == None:
            img1 = self.img
        if img2 == None:
            raise ValueError("img2必须输入被寻找图片")
        else:
            img2 = cv2.imread(img2)
        h, w = img2.shape[:2]  # 获取模板尺寸
        func = func_dict.get(func, None)
        result = cv2.matchTemplate(img1, img2, func)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
        yloc, xloc = np.where(result >= xsd)
        if len(xloc):
            self.min_val, self.max_val, self.min_loc, self.max_loc = min_val, max_val, min_loc, max_loc
            print(self.min_val, self.max_val, self.min_loc, self.max_loc)
            # 假设有多个匹配位置的左上角坐标列表
            locations = [self.min_loc, self.max_loc]
            for loc in locations:
                bottom_right = (loc[0] + w, loc[1] + h)
                cv2.rectangle(img1, loc, bottom_right, (0, 0, 255), 1)  # 红色框，线宽1
        else:
            self.min_val, self.max_val, self.min_loc, self.max_loc = None,None,None,None
            print("没有识别到对象")
        return self 

    def HSV颜色选取(self,HSV颜色范围:tuple):
        lower, upper = HSV颜色范围
        if len(self.img.shape) != 3:
            print("图像必须是3通道")
            return None
        img_hsv = cv2.cvtColor(self.img, cv2.COLOR_BGR2HSV)
        lower_red = np.array(lower)
        upper_red = np.array(upper)
        mask = cv2.inRange(img_hsv, lower_red, upper_red)
        self.img = cv2.bitwise_and(self.img, self.img, mask=mask)
        return self

    # 图片寻找到颜色，黑白对照，白色即为寻找到的色域
    def RGB颜色选取(self,ps):
        lower, upper = self.__color_to_range(ps)  # 设置RGB下限和上限
        if lower is None or upper is None:
            return None
        img = cv2.cvtColor(self.img, cv2.COLOR_BGR2RGB)
        mask = cv2.inRange(img, np.array(lower), np.array(upper))
        res  = cv2.bitwise_and(img, img, mask=mask)
        img = cv2.cvtColor(res, cv2.COLOR_RGB2GRAY)  # 转灰度单通道
        ret, self.img = cv2.threshold(img, 1, 255, 0)  # 二值化
        return self

    def 寻找二值图白色区域(self, min_area=1, h=None, w=None):
        """
        在二值图中寻找白色区域，优先级：距离中心(h/2, w/2)越近越优先
        标出所有有效区域（浅灰框），最优区域用深灰框突出
        :param min_area: 最小白色区域面积（像素数，默认1）
        :param h: 图像高度（用于计算中心y坐标）
        :param w: 图像宽度（用于计算中心x坐标）
        :return: 最优色块的左上角和右下角坐标 ((x1,y1), (x2,y2))，未找到返回(None, None)
        """
        # 验证参数和图像格式
        if len(self.img.shape) != 2:
            print("错误：图像必须是单通道二值图（先调用RGB颜色选取）")
            return None, None
        if h is None or w is None:
            print("错误：必须传入图像的高度h和宽度w")
            return None, None

        # 计算目标中心坐标（h/2, w/2）
        target_center = (w // 2, h // 2)  # (中心x, 中心y)

        # 查找白色区域轮廓
        mask = self.img
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            print("未找到白色区域")
            return None, None

        # 筛选有效区域（仅过滤面积<min_area的噪声）
        valid_contours = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area >= min_area:
                # 计算当前色块的中心坐标
                x, y, cnt_w, cnt_h = cv2.boundingRect(cnt)
                cnt_center_x = x + cnt_w // 2
                cnt_center_y = y + cnt_h // 2

                # 计算色块中心到目标中心的欧氏距离
                distance = np.sqrt(
                    (cnt_center_x - target_center[0])**2 + 
                    (cnt_center_y - target_center[1])**2
                )

                valid_contours.append( (cnt, area, distance, (cnt_center_x, cnt_center_y), (x, y, cnt_w, cnt_h)) )

        if not valid_contours:
            print(f"未找到面积≥{min_area}像素的白色区域")
            return None, None

        # 按距离升序排序（距离越近，优先级越高）
        valid_contours.sort(key=lambda x: x[2])
        best_contour, best_area, best_distance, best_center, best_rect = valid_contours[0]
        x_best, y_best, w_best, h_best = best_rect
        top_left = (x_best, y_best)
        bottom_right = (x_best + w_best, y_best + h_best)

        # ========== 标记所有有效区域（浅灰色框，线宽1） ==========
        for idx, (cnt, area, distance, center, rect) in enumerate(valid_contours):
            x, y, cnt_w, cnt_h = rect
            # 浅灰色框（160），线宽1，区分所有有效区域
            cv2.rectangle(self.img, (x, y), (x + cnt_w, y + cnt_h), 160, 1)
            # 显示每个区域的序号、距离、面积（避免文字重叠，位置微调）
            text_y = y - 10 if y - 10 > 10 else y + cnt_h + 20
            cv2.putText(
                self.img, f"#{idx+1} Dist:{distance:.1f}",
                (x, text_y), cv2.FONT_HERSHEY_SIMPLEX,
                0.4, 160, 1
            )

        # ========== 标记最优区域（深灰色框，线宽3，突出显示） ==========
        cv2.rectangle(self.img, top_left, bottom_right, 60, 3)  # 深灰色（60），线宽3
        # 最优区域文字加粗（线宽2），位置在框上方
        cv2.putText(
            self.img, f"Best Dist:{best_distance:.1f}",
            (x_best, y_best - 30), cv2.FONT_HERSHEY_SIMPLEX,
            0.5, 60, 2
        )
        cv2.putText(
            self.img, f"Area:{int(best_area)}",
            (x_best, y_best - 15), cv2.FONT_HERSHEY_SIMPLEX,
            0.5, 60, 2
        )

        # 调试信息：输出所有有效区域和最优区域
        print(f"共找到{len(valid_contours)}个有效白色区域")
        print(f"最优区域 - 距离中心{best_distance:.1f}像素，面积{int(best_area)}像素，坐标：{top_left} - {bottom_right}")
        return (top_left, bottom_right)
    
    def 寻找二值图白色区域_加合并(self, min_area=1, h=None, w=None, merge_threshold=5, aspect_ratio_threshold=0.8):
        """
        在二值图中寻找白色区域，优先级：距离中心(h/2, w/2)越近越优先
        核心功能：横向合并区域截取中心1/2宽度，返回竖向坐标（无可视化画框）
        :param min_area: 最小白色区域面积（像素数，默认1）
        :param h: 图像高度（用于计算中心y坐标）
        :param w: 图像宽度（用于计算中心x坐标）
        :param merge_threshold: 合并阈值（像素，默认30，两个框距离小于此值则合并）
        :param aspect_ratio_threshold: 宽高比阈值（默认0.8，<0.8视为竖向，>1视为横向需裁剪）
        :return: 最优色块的左上角和右下角坐标 ((x1,y1), (x2,y2))，未找到返回(None, None)
        """
        # 验证参数和图像格式
        if len(self.img.shape) != 2:
            print("错误：图像必须是单通道二值图（先调用RGB颜色选取）")
            return None, None
        if h is None or w is None:
            print("错误：必须传入图像的高度h和宽度w")
            return None, None

        # 计算目标中心坐标（h/2, w/2）
        target_center = (w // 2, h // 2)  # (中心x, 中心y)

        # 查找白色区域轮廓
        mask = self.img
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            print("未找到白色区域")
            return None, None

        # 第一步：筛选有效区域（过滤面积<min_area）
        valid_contours = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area >= min_area:
                x, y, cnt_w, cnt_h = cv2.boundingRect(cnt)
                aspect_ratio = cnt_w / cnt_h if cnt_h > 0 else 1.0
                cnt_center_x = x + cnt_w // 2
                cnt_center_y = y + cnt_h // 2
                valid_contours.append( 
                    (cnt, area, (cnt_center_x, cnt_center_y), (x, y, cnt_w, cnt_h), aspect_ratio) 
                )

        if not valid_contours:
            print(f"未找到面积≥{min_area}像素的白色区域")
            return None, None

        # 第二步：合并距离相近的区域
        merged_regions = []
        used = [False] * len(valid_contours)

        for i in range(len(valid_contours)):
            if used[i]:
                continue

            current_cnt, current_area, current_center, current_rect, current_ar = valid_contours[i]
            current_x, current_y, current_w, current_h = current_rect
            merge_x1 = current_x
            merge_y1 = current_y
            merge_x2 = current_x + current_w
            merge_y2 = current_y + current_h
            merge_area = current_area
            merge_contours = [current_cnt]

            # 寻找所有距离当前组小于阈值的区域
            for j in range(i + 1, len(valid_contours)):
                if used[j]:
                    continue

                j_cnt, j_area, j_center, j_rect, j_ar = valid_contours[j]
                j_x, j_y, j_w, j_h = j_rect
                j_x1, j_y1 = j_x, j_y
                j_x2, j_y2 = j_x + j_w, j_y + j_h

                # 计算两个边界框的最小距离
                dx = max(0, merge_x1 - j_x2, j_x1 - merge_x2)
                dy = max(0, merge_y1 - j_y2, j_y1 - merge_y2)
                min_distance = dx + dy

                if min_distance < merge_threshold:
                    used[j] = True
                    merge_area += j_area
                    merge_contours.append(j_cnt)
                    merge_x1 = min(merge_x1, j_x1)
                    merge_y1 = min(merge_y1, j_y1)
                    merge_x2 = max(merge_x2, j_x2)
                    merge_y2 = max(merge_y2, j_y2)

            # 计算合并后区域的基础信息
            merge_w = merge_x2 - merge_x1
            merge_h = merge_y2 - merge_y1
            merge_center_x = int(merge_x1 + merge_w / 2)
            merge_center_y = int(merge_y1 + merge_h / 2)
            merge_aspect_ratio = merge_w / merge_h if merge_h > 0 else 1.0

            # 核心逻辑：横向区域裁剪为中心1/2宽度
            final_x1, final_y1, final_x2, final_y2 = merge_x1, merge_y1, merge_x2, merge_y2
            if merge_aspect_ratio >= 1.0:  # 横向区域（宽≥高）
                print(f"检测到横向合并区域（宽{merge_w}，高{merge_h}），裁剪为中心1/2宽度")
                # 计算裁剪后的宽度（原宽度的50%）
                crop_width = int(merge_w * 0.5)
                # 以合并区域中心为基准裁剪
                final_x1 = merge_center_x - crop_width // 2
                final_x2 = merge_center_x + crop_width // 2
                # 高度保持不变，确保不超出图像边界
                final_x1 = max(0, final_x1)
                final_x2 = min(w, final_x2)
                final_y1 = max(0, final_y1)
                final_y2 = min(h, final_y2)

            # 更新合并区域的最终边界框
            final_merge_rect = (final_x1, final_y1, final_x2 - final_x1, final_y2 - final_y1)
            final_aspect_ratio = (final_x2 - final_x1) / (final_y2 - final_y1) if (final_y2 - final_y1) > 0 else 1.0
            
            merged_regions.append( 
                (merge_contours, merge_area, (merge_center_x, merge_center_y), 
                final_merge_rect, final_aspect_ratio) 
            )

        if not merged_regions:
            print("合并后无有效区域")
            return None, None

        # 第三步：按距离中心排序，选择最优区域
        merged_with_distance = []
        for region in merged_regions:
            merge_contours, merge_area, merge_center, merge_rect, merge_ar = region
            merge_center_x, merge_center_y = merge_center
            distance = np.sqrt(
                (merge_center_x - target_center[0])**2 + 
                (merge_center_y - target_center[1])**2
            )
            merged_with_distance.append( (region, distance) )

        # 按距离升序排序
        merged_with_distance.sort(key=lambda x: x[1])
        best_region, best_distance = merged_with_distance[0]
        best_merge_contours, best_merge_area, best_merge_center, best_merge_rect, best_ar = best_region
        best_x1, best_y1, best_w_merge, best_h_merge = best_merge_rect
        best_x2 = best_x1 + best_w_merge
        best_y2 = best_y1 + best_h_merge
        top_left = (best_x1, best_y1)
        bottom_right = (best_x2, best_y2)

        # 调试信息（保留关键日志，便于排查）
        print(f"原始有效区域数：{len(valid_contours)}，合并后区域数：{len(merged_regions)}")
        print(f"最优区域 - 距离中心{best_distance:.1f}像素，宽高比{best_ar:.2f}，坐标：{top_left} - {bottom_right}")
        return (top_left, bottom_right)
    
    def 灰度(self):
        self.img = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY)
        return self

    def 清除杂点(self):
        self.img = cv2.fastNlMeansDenoisingColored(self.img, None, 10, 10, 7, 21)
        return self

    def 获取轮廓(self,轮廓面积范围=(),轮廓周长范围=(),轮廊检索模式=cv2.RETR_TREE,轮廓逼近方法=cv2.CHAIN_APPROX_SIMPLE):
        """
        :param 轮廓面积范围: 按像素点算，如1920,1080的面积为1920*1080
        :param 轮廓周长范围: 轮廓周长筛选
        :param 轮廊检索模式:
            cv2.RETR_EXTERNAL：输出轮廓中只有外侧轮廓信息；
            cv2.RETR_LIST：以列表形式输出轮廓信息，各轮廓之间无等级关系；
            cv2.RETR_CCOMP：输出两层轮廓信息，即内外两个边界（下面将会说到contours的数据结构）；
            cv2.RETR_TREE：以树形结构输出轮廓信息。

        :param 轮廓逼近方法:
            cv2.CHAIN_APPROX_SIMPLE 存储线上的所有点
            cv2.CHAIN_APPROX_NONE 存储关键点,删除冗余的点，如直线时，只存储两端的点,节省内存
        :return:  保留轮廓后的图像,背景为黑色
        """

        轮廓列表, 层次结构 = cv2.findContours(self.img, 轮廊检索模式, 轮廓逼近方法)
        def 筛选(轮廓列表,特征):
            新的轮廓列表 = []
            for cnt in 轮廓列表:
                if 特征==1:
                    轮廓面积 = cv2.contourArea(cnt)
                    if 轮廓面积范围[0] < 轮廓面积 < 轮廓面积范围[1]:
                        新的轮廓列表.append(cnt)
                elif 特征==2:
                    轮廓周长 = cv2.arcLength(cnt, True)
                    if 轮廓周长范围[0] < 轮廓周长 < 轮廓周长范围[1]:
                        新的轮廓列表.append(cnt)
            return 新的轮廓列表

        if 轮廓面积范围 and 轮廓周长范围:
            新的轮廓列表 = 筛选(轮廓列表,1)
            新的轮廓列表 = 筛选(新的轮廓列表, 2)
        elif 轮廓面积范围:
            新的轮廓列表 = 筛选(轮廓列表,1)
        elif 轮廓周长范围:
            新的轮廓列表 = 筛选(轮廓列表,2)
        else:
            新的轮廓列表 = 轮廓列表
        self.轮廓列表 = 新的轮廓列表
        return self

    # 旋转angle角度，缺失背景黑色（0, 0, 0）填充
    def 旋转纠正(self,angle):
        (h, w) = self.img.shape[:2]
        (cX, cY) = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D((cX, cY), -angle, 1.0)
        cos = np.abs(M[0, 0])
        sin = np.abs(M[0, 1])
        nW = int((h * sin) + (w * cos))
        nH = int((h * cos) + (w * sin))
        M[0, 2] += (nW / 2) - cX
        M[1, 2] += (nH / 2) - cY
        self.img = cv2.warpAffine(self.img, M, (nW, nH), borderValue=(0, 0, 0))
        return self

    def 颠倒颜色(self):
        self.img = 255-self.img
        return self

    def 膨胀(self,value1,value2):
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (value1,value2))
        self.img = cv2.dilate(self.img, kernel)
        return self

    def 腐蚀(self,value1,value2):
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (value1,value2))  # 可以修改卷积核大小来增加腐蚀效果，越大腐蚀越强
        self.img = cv2.erode(self.img, kernel)
        return self

    # 先腐蚀后膨胀的操作称为开运算
    # 开运算的作用：消除细小物体、在窄区域分离物体、平滑大物体边界等。
    def 开操作(self,腐蚀度:tuple,膨胀度:tuple):
        self.腐蚀(*腐蚀度).膨胀(*膨胀度)
        return self
    # 轮廓线更为光滑，但与开操作相反的是，它通常连接狭窄的间断和长细的鸿沟，消除小的孔洞，并填补轮廓线中的断裂
    def 闭操作(self,膨胀度,腐蚀度):
        self.膨胀(*膨胀度).腐蚀(*腐蚀度)
        return self

    def 等比缩放(self,x,img=None):
        if img is None:
            img = self.img
        self.img = cv2.resize(img,None,fx=x,fy=x,interpolation=cv2.INTER_LINEAR)
        return self

    def 中值滤波(self,孔径线性尺寸=3):
        """
        :param 孔径线性尺寸: 它必须是奇数且大于 1，例如：3、5、7
        :return: self对象
        """
        self.img = cv2.medianBlur(self.img, 孔径线性尺寸)
        return self

    def 连通区域(self,宽=(),高=()):
        """
        num_labels：所有连通域的数目
        labels：图像上每一像素的标记，用数字1、2、3…表示（不同的数字表示不同的连通域）
        stats：每一个标记的统计信息，是一个5列的矩阵，每一行对应每个连通区域的外接矩形的 x（左上角）、y（左上角）、width（宽度）、height（高度）和面积（点的数量），示例如下： 0 0 720 720 291805。
        centroids：连通域的中心。
        :return:
        """
        self.连通区域信息 = []
        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(self.img)
        # print(num_labels, "\n======\n",labels,"\n======\n", stats,"\n======\n", centroids)
        for label in stats:
            if 宽 and 高:
                if 宽[0]<=label[2]<=宽[1] and 高[0]<=label[3]<=高[1]:
                    # x,y= label[0],label[1]
                    # x2,y2 = x + label[2],y + label[3]
                    # self.img = self.img[y:y2,x:x2]
                    self.连通区域信息.append(list(label))
        return self


        # print("num_labels",num_labels,"\n", "labels",labels,"\n","stats",stats, "\n","centroids",centroids)
    def 寻找色块(self, hex_color, tolerance=0, min_area=1, filter_noise=False):
        """
        在图像中寻找符合指定颜色范围的色块（优化版：抗干扰、可过滤小色块）
        :param hex_color: 目标颜色的16进制字符串（例如"FFFF00"表示黄色）
        :param tolerance: 颜色允许的偏差范围（0-255，默认50）
        :param min_area: 最小色块面积（像素数，默认10，过滤过小的噪声色块）
        :param filter_noise: 是否启用噪声过滤（默认True，通过形态学操作去除杂点）
        :return: 最大色块的左上角和右下角坐标元组 ((x1,y1), (x2,y2))，未找到返回None
        """
        # 1. 验证16进制颜色格式
        if len(hex_color) != 6:
            print("错误：16进制颜色必须是6位（例如'FFFF00'）")
            return None,None
        try:
            r = int(hex_color[:2], 16)  # 红色分量
            g = int(hex_color[2:4], 16) # 绿色分量
            b = int(hex_color[4:], 16)  # 蓝色分量
        except ValueError:
            print("错误：无效的16进制颜色（请检查格式）")
            return None,None

        # 2. 计算BGR颜色范围（适配OpenCV格式）
        lower = (
            max(0, b - tolerance),  # B通道下限
            max(0, g - tolerance),  # G通道下限
            max(0, r - tolerance)   # R通道下限
        )
        upper = (
            min(255, b + tolerance),  # B通道上限
            min(255, g + tolerance),  # G通道上限
            min(255, r + tolerance)   # R通道上限
        )

        # 生成颜色掩码并优化（抗干扰）
        mask = cv2.inRange(self.img, np.array(lower), np.array(upper))
        
        # 过滤噪声：通过形态学操作去除小杂点（如孤立的像素）
        if filter_noise:
            # 定义3x3的卷积核（可根据噪声大小调整）
            kernel = np.ones((3, 3), np.uint8)
            # 先腐蚀（去除细小杂点）再膨胀（恢复色块形状）
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        # 4查找轮廓并筛选有效色块
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            print("未找到符合颜色的色块")
            return None,None

        # 过滤面积过小的色块（排除噪声）
        valid_contours = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area >= min_area:  # 只保留面积≥min_area的色块
                valid_contours.append( (cnt, area) )
        
        if not valid_contours:
            print(f"未找到面积≥{min_area}像素的色块")
            return None,None

        # 筛选最大的有效色块
        # 按面积排序，取最大的轮廓
        valid_contours.sort(key=lambda x: x[1], reverse=True)  # 降序排序
        best_contour, max_area = valid_contours[0]  # 最大面积的轮廓

        # 计算边界框坐标并标记
        x, y, w, h = cv2.boundingRect(best_contour)
        top_left = (x, y)
        bottom_right = (x + w, y + h)
        
        # 标记时增加文本信息（显示面积）
        cv2.rectangle(self.img, top_left, bottom_right, (0, 255, 0), 2)  # 绿色框
        cv2.putText(
            self.img, 
            f"Area: {int(max_area)}",  # 显示面积
            (x, y - 10),  # 文本位置（框上方）
            cv2.FONT_HERSHEY_SIMPLEX, 
            0.5, (0, 255, 0), 2  # 字体大小、颜色、线宽
        )

        # 调试信息：显示找到的有效色块数量
        print(f"找到{len(valid_contours)}个有效色块，最大面积为{int(max_area)}像素")
        return (top_left, bottom_right)

    @staticmethod
    def 获取内存图像(内存地址,长度):
        imgbt = ctypes.string_at(内存地址,长度)
        dataEnc = BytesIO(imgbt)
        # 使用Image.open,会和pyqt5冲突,导致界面崩溃，原因未知
        # img = Image.open(dataEnc)
        # img = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
        with dataEnc as f:
            a = f.read()
        img = cv2.imdecode(np.frombuffer(a, np.uint8), cv2.IMREAD_COLOR)

        return img

    def 设置窗口大小(self,宽:int,高:int,窗口名称=None,是否要置顶 = False):
        if 窗口名称 is None:
            窗口名称 = self.windowName
        cv2.namedWindow(窗口名称, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(窗口名称, 宽,高)
        if 是否要置顶:
            # 设置窗口置顶（1=启用置顶，0=取消置顶）
            cv2.setWindowProperty(窗口名称, cv2.WND_PROP_TOPMOST, 1)
        return self

    def 设置图片大小(self,X轴缩放倍数 = 0.5,Y轴缩放倍数 = 0.5,img=None):
        if img is None:
            img = self.img
        self.img = cv2.resize(img,None,fx=X轴缩放倍数,fy=Y轴缩放倍数,interpolation=cv2.INTER_LINEAR)
        return self

    # 查找图像的强度
    def 边缘检测(self,最小磁滞阈值=100,最大磁滞阈值=200):
        self.img = cv2.Canny(self.img, 最小磁滞阈值, 最大磁滞阈值)
        return self

    # def 特征检测(self):
    #     if len(self.img.shape)==2 or self.img.shape[2]==1:
    #         self.img = self.灰度()

    def 绘制轮廊(self,img=None,轮廓列表=None):
        if img is None:
            img = self.img
        if 轮廓列表 is None:
            轮廓列表 = self.轮廓列表
        通道 = self.获取通道数(img)
        画笔 = (255) if 通道 == 1  else  (0, 0, 255)
        cv2.drawContours(img, 轮廓列表, -1, 画笔, 3)
        return self

    def 图像裁剪(self,x1,y1,x2,y2):
        self.img = self.img[y1:y2,x1:x2]
        return self

    @staticmethod
    def 获取轮廓面积(轮廓):
        return cv2.contourArea(轮廓)

    @staticmethod
    def 获取轮廊范围(轮廊):
        x,y,w,h =cv2.boundingRect(轮廊)
        return x,y,w,h

# 1. 全屏截图
def capture_full_screen():
    with mss.mss() as sct:
        # 获取第一个显示器的全屏尺寸
        monitor = sct.monitors[1]  # monitors[0]是虚拟全屏，monitors[1]是物理屏幕
        # 截图并转为numpy数组（BGR格式，适配OpenCV）
        img = np.array(sct.grab(monitor))
        # img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)  # 去除Alpha通道
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)  # 替代 COLOR_RGBA2BGR
    return img

# 2. 指定区域截图（x1,y1=左上角坐标；x2,y2=右下角坐标）
def capture_specify_area(x1, y1, x2, y2):
    with mss.mss() as sct:
        # 定义截图区域（left, top, width, height）
        monitor = {"top": y1, "left": x1, "width": x2 - x1, "height": y2 - y1}
        # 截图并转换格式
        img = np.array(sct.grab(monitor))
        # img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)  # 替代 COLOR_RGBA2BGR
    return img

if __name__ == "__main__":
    hight,weith = 900 , 1600
    new_hight = int(hight /3)
    new_weith = int(weith /3)


    # Find_eyes = CV(img=capture_full_screen())
    # Find_eyes.设置窗口大小(new_weith,new_hight)
    # Find_eyes.显示图像()
    windows_name = "location"
    h,w = 90,160
    top_x,top_y = int(weith/2-w/2) , int(hight/2-h/2)
    print(top_x,top_y)
    mose = KMLJ(0)
    while True:
        Find_eyes = CV(img=capture_specify_area(top_x,top_y,top_x+w,top_y+h),windowName=windows_name)
        Find_eyes.设置窗口大小(w,h)

        # 用图片找位置
        # Find_eyes.模板匹配(img2="head.png", xsd= 0.7)

        top_loc,bottom_loc = Find_eyes.寻找色块(hex_color="FFFF00")
        print(top_loc)
        Find_eyes.显示视频()
        # if top_loc != None and bottom_loc != None:
        #     mose.MoveR(np.mean(top_loc[0] + bottom_loc[0]-150),np.mean(top_loc[1] + bottom_loc[1]-80))
        #     print(f"移动到({np.mean(top_loc[0] + bottom_loc[0])},{np.mean(top_loc[1] + bottom_loc[1])})")
            
       # 3. 检测按键：按ESC键（ASCII码27）退出循环
        key = cv2.waitKey(50)  # 1毫秒延迟，不阻塞实时刷新
        if key == 27:  # ESC键
            print("检测到ESC键，退出循环")
            break

    # 4. 退出循环后关闭所有窗口
    cv2.destroyAllWindows()