# dcaro's Kalman Filter to estimate the gaze position from EOG
# started: 11-May-2025
# last edited: 11-May-2025
# by: dcaro, HMI project - IUCRC BRAIN, Tecnológico de Monterrey
import numpy as np

class KF:
    def __init__(self, 
                 initial_pos_h: float,
                 initial_vel_h: float, 
                 initial_pos_v: float, 
                 initial_vel_v: float,
                 accel_variance: float,
                 H: np.ndarray,
                 R: np.ndarray,
                 ) -> None:
        
        # State: [pH, vH, pV, vV]
        self._x = np.array([initial_pos_h, 
                            initial_vel_h,
                            initial_pos_v, 
                            initial_vel_v])
        
        # Covariance of state GRV
        self._P = np.eye(4)

        self._H = H
        self._R = R
        self._accel_variance = accel_variance

    def predict(self, dt: float):
        # x = F x
        # P = F P Ft + G Gt a
        F = np.array([[1, dt, 0, 0], 
                      [0, 1, 0, 0], 
                      [0, 0, 1, dt],
                      [0, 0, 0, 1]])
        
        q11 = (dt**4) / 4
        q12 = (dt**3) / 2
        q22 = dt**2
        Q = self._accel_variance * np.array([[q11, q12, 0, 0], 
                                             [q12, q22, 0, 0],
                                             [0, 0, q11, q12],
                                             [0, 0, q12, q22]])
        new_x = F @ self._x
        new_P = F @ self._P @ F.T + Q
        
        self._x = new_x
        self._P = new_P

    def update(self, z:np.ndarray):
        # y = z - H x
        # S = H P Ht
        # K = P Ht S^-1
        # x = x + K y
        # P = (I - K H) * P

        y = z - self._H @ self._x
        S = self._H @ self._P @ self._H.T + self._R
        K = self._P @ self._H.T @ np.linalg.inv(S)
        
        new_x = self._x + K @ y
        new_P = (np.eye(4) - K @ self._H) @ self._P

        self._x = new_x
        self._P = new_P
    
    def dcaro_gets_HR(my_window, my_coords):
        r = my_window[0, :]
        l = my_window[1, :]
        t = my_window[2, :]
        b = my_window[3, :]

        Xtr = my_coords.T @ r
        Xtl = my_coords.T @ l
        Xtt = my_coords.T @ t
        Xtb = my_coords.T @ b

        XtX = my_coords.T @ my_coords
        h_R = np.linalg.inv(XtX) @ Xtr
        h_L = np.linalg.inv(XtX) @ Xtl
        h_T = np.linalg.inv(XtX) @ Xtt
        h_B = np.linalg.inv(XtX) @ Xtb

        H = np.zeros((4,4))
        H[0, 0] = h_R[0]    # h_RH
        H[0, 2] = h_R[1]    # h_RV
        H[1, 0] = h_L[0]    # h_LH
        H[1, 2] = h_L[1]    # h_LV
        H[2, 0] = h_T[0]    # h_TH
        H[2, 2] = h_T[1]    # h_TV
        H[3, 0] = h_B[0]    # h_BH
        H[3, 2] = h_B[1]    # h_BV

        res_R = my_window[0, :] - my_coords @ h_R 
        res_L = my_window[1, :] - my_coords @ h_L
        res_T = my_window[2, :] - my_coords @ h_T
        res_B = my_window[3, :] - my_coords @ h_B
        residuals = np.vstack([res_R, res_L, res_T, res_B])  
        R = np.cov(residuals)

        return H, R

    @property 
    def mean(self) -> np.array:
        return self._x
    
    @property
    def cov(self) -> np.array:
        return self._P
    
    @property 
    def gaze(self) -> np.ndarray:
        return np.array([self._x[0], self._x[2]])
    
class KF2:
    def __init__(self, init_state, P0, H4, R4, 
                 sigma_a2, sigma_b2, dt):
        # Initial state: [pH vH pV vV bH bV]
        self._x = np.array(init_state, float)
        self._P = P0

        F = np.eye(6)
        F[0, 1] = dt
        F[2, 3] = dt
        self._F = F

        q11 = (dt**4) / 4
        q12 = (dt**3) / 2
        q22 = dt**2
        Q_pos = sigma_a2 * np.array([[q11, q12, 0, 0], 
                                     [q12, q22, 0, 0],
                                     [0, 0, q11, q12],
                                     [0, 0, q12, q22]])
        Q_bias = sigma_b2 * np.eye(2)
        self._Q = np.block([[Q_pos, np.zeros((4, 2))],
                            [np.zeros((2, 4)), Q_bias]])
        
        self._H = np.hstack([H4, np.eye(4, 2)])
        self._R = R4

    def predict(self):
        self._x = self._F @ self._x
        self._P = self._F @ self._P @ self._F.T + self._Q

    def update(self, z):
        y  = z - (self._H @ self._x)
        S = self._H @ self._P @ self._H.T + self._R
        K = self._P @ self._H.T @ np.linalg.inv(S)
        self._x = self._x + K @ y 
        self._P = (np.eye(6) - K @ self._H) @ self._P

    def dcaro_gets_HR(my_window, my_coords):
        r = my_window[0, :]
        l = my_window[1, :]
        t = my_window[2, :]
        b = my_window[3, :]

        Xtr = my_coords.T @ r
        Xtl = my_coords.T @ l
        Xtt = my_coords.T @ t
        Xtb = my_coords.T @ b

        XtX = my_coords.T @ my_coords
        h_R = np.linalg.inv(XtX) @ Xtr
        h_L = np.linalg.inv(XtX) @ Xtl
        h_T = np.linalg.inv(XtX) @ Xtt
        h_B = np.linalg.inv(XtX) @ Xtb

        H = np.zeros((4,4))
        H[0, 0] = h_R[0]    # h_RH
        H[0, 2] = h_R[1]    # h_RV
        H[1, 0] = h_L[0]    # h_LH
        H[1, 2] = h_L[1]    # h_LV
        H[2, 0] = h_T[0]    # h_TH
        H[2, 2] = h_T[1]    # h_TV
        H[3, 0] = h_B[0]    # h_BH
        H[3, 2] = h_B[1]    # h_BV

        res_R = my_window[0, :] - my_coords @ h_R 
        res_L = my_window[1, :] - my_coords @ h_L
        res_T = my_window[2, :] - my_coords @ h_T
        res_B = my_window[3, :] - my_coords @ h_B
        residuals = np.vstack([res_R, res_L, res_T, res_B])  
        R = np.cov(residuals)

        return H, R

    @property
    def gaze(self):
        return self._x[0], self._x[2]

