import cv2
import numpy as np
import copy

class ZoneDrawerHelper():
    def __init__(self) -> None:
        self.custom_green = (2, 115, 36)
        self.font = cv2.FONT_HERSHEY_DUPLEX
        
    def draw(self, im0:np.ndarray, frame_width,frame_height:int, upper_ratio, lower_ratio):
        
        alpha = 0.5

        # top zone
        upper_y = int(frame_height * upper_ratio)
        if upper_y > 0:
            zone = im0[0:upper_y, 0:frame_width]
            overlay = copy.deepcopy(zone)
            cv2.rectangle(overlay, (0, 0), (frame_width, upper_y), (128, 128, 128), -1)
            cv2.putText(overlay, "UNUSED ZONE", (25, 35), self.font, 1, (255, 255, 255), 2, cv2.LINE_AA)
            im0[0:upper_y, 0:frame_width] = cv2.addWeighted(overlay, alpha, zone, 1 - alpha, 0)

        # bottom zone
        lower_y = int(frame_height * lower_ratio)
        if lower_y < frame_height:
            zone = im0[lower_y:frame_height, 0:frame_width]
            overlay = copy.deepcopy(zone)
            cv2.rectangle(overlay, (0, 0), (overlay.shape[1], overlay.shape[0]), (128, 128, 128), -1)
            cv2.putText(overlay, "LEFT LANE", (frame_width//4, 25), self.font, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.putText(overlay, "RIGHT LANE", (int(frame_width*0.61), 25), self.font, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
            im0[lower_y:frame_height, 0:frame_width] = cv2.addWeighted(overlay, alpha, zone, 1 - alpha, 0)

        #draw line for split LANE
        cv2.line(im0, (frame_width//2, 0), (frame_width//2, frame_height), (38,41,175), thickness=4)

