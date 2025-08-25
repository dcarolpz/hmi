clear
clc
close all
load('Cal_581.mat')

fontsize = 12;

lw = 1.5;
th = 1.5;
fs = 250;
lo = 0.1;                               % Highpass cutoff frequency
hi = 50;                                % Lowpass cutoff frequency
[A,B,C,D] = butter(2,[lo hi]/(fs/2));
[sos,g] = ss2sos(A,B,C,D);
f = 1:4;

EOG = filtfilt(sos,g,my_window')';
dcaro_stacked(EOG,'fs',250,'labels',{'Right','Left','Top','Bottom'} ...
    ,'lw',lw,'color','k','scalecol','r','scale',10000)
title('EOG Signals After Bandpass Filter')
xlabel('Time (s)')
ylabel('Channel')
box on
set(gca,'fontsize',fontsize)

EOG = movmean(EOG,25,2);
dcaro_stacked(EOG,'fs',250,'labels',{'Derecha','Izquierda','Arriba','Abajo'} ...
    ,'lw',lw,'color','k','scalecol','r','scale',10000)
title('Signal after Moving Average Filter')
xlabel('Tiempo (s)')
ylabel('Canal')
box on

EOG_diff = EOG;
for i = 1:size(EOG_diff,1)
    for k = 2:size(EOG_diff,2)-1
        EOG_diff(i,k) = (EOG(i,k+1)-EOG(i,k))./(1/fs);
    end
end
dcaro_stacked(EOG_diff,'fs',250,'labels',{'Derecha','Izquierda','Arriba','Abajo'} ...
    ,'lw',2,'color','k','scalecol','r','scale',100000)
title('Derivada por canal')
xlabel('Tiempo (s)')
ylabel('Canal')
box on
moves = [2.6073 7.05845 11.6414 15.7006 9.28996 13.8849];
returns = [3.6192 8.06223 12.6452 16.7043 9.69387 14.2889];
for i = 1:6
    if i < 5
        my_color = '#efed83';
    else
        my_color = '#61cd54';
    end
    v = [moves(i) -1/eps; returns(i) -1/eps; 
        returns(i) 1/eps; moves(i) 1/eps];
    patch('Faces',f,'Vertices',v,'FaceColor',my_color,'EdgeColor','none', ...
        'FaceAlpha',0.3);
end

horizontal_diff = EOG_diff(1,:) - EOG_diff(2,:);
vertical_diff = EOG_diff(3,:) - EOG_diff(4,:);

blinks = my_coords(3,:);
blinks(1:285) = [];
blinks = [blinks zeros(1,285)];
my_coords(3,:) = blinks; 
% dcaro_stacked([horizontal_diff;vertical_diff;0.5e5*my_coords],'fs',250,'labels', ...
%     {'Derivada horizontal','Derivada vertical','Posición X','Posición Y','Dobles parpadeos'}, ...
%     'lw',lw,'color','k','scalecol','r')
% title('Derivada bipolar y objetivos')
% xlabel('Tiempo (s)')
% ylabel('Canal')

v_tresh = th*std(vertical_diff);
h_tresh = th*std(horizontal_diff);

coords = my_coords(1:2,:);
dcaro_stacked([horizontal_diff;vertical_diff;0.5e5*coords],'fs',250,'labels', ...
    {'Horizontal','Vertical','Posición X','Posición Y'}, ...
    'lw',lw,'color','k','scalecol','r','scale',105900)
% yline(v_tresh + 2*105900,'r--','LineWidth',lw)
% yline(2*105900 - v_tresh,'r--','LineWidth',lw)
% yline(h_tresh + 3*105900,'r--','LineWidth',lw)
% yline(3*105900 - h_tresh,'r--','LineWidth',lw)
title('Gestos oculares')
moves = [2.6073 7.05845 11.6414 15.7006];
returns = [3.6192 8.06223 12.6452 16.7043];
for i = f
    v = [moves(i) -1/eps; returns(i) -1/eps; 
        returns(i) 1/eps; moves(i) 1/eps];
    patch('Faces',f,'Vertices',v,'FaceColor','#efed83','EdgeColor','none', ...
        'FaceAlpha',0.3);
end
xlabel('Tiempo (s)')
ylabel('Canal')
box on

dcaro_stacked([vertical_diff;0.5e5*blinks],'fs',250,'labels',{'Vertical','Parpadeos'}, ...
    'lw',lw,'color','k','scalecol','r','scale',140000)
yline(v_tresh + 140000,'r--','LineWidth',lw)
yline(140000 - v_tresh,'r--','LineWidth',lw)
title('Derivada vertical y parpadeos')
moves = [9.28996 13.8849];
returns = [9.69387 14.2889];
for i = 1:2
    v = [moves(i) -1/eps; returns(i) -1/eps; 
        returns(i) 1/eps; moves(i) 1/eps];
    patch('Faces',f,'Vertices',v,'FaceColor','#61cd54','EdgeColor','none', ...
        'FaceAlpha',0.3);
end
xlabel('Tiempo (s)')
ylabel('Canal')
box on

dcaro_stacked([horizontal_diff;vertical_diff; 0.5e5*my_coords],'fs',250,'labels', ...
    {'H. Der.','V. Der.','X Pos.','Y Pos.','DEB'}, ...
    'lw',lw,'color','k','scalecol','r','scale',95000)
yline(v_tresh + 3*95000,'r--','LineWidth',lw)
yline(3*95000 - v_tresh,'r--','LineWidth',lw)
yline(h_tresh + 4*95000,'r--','LineWidth',lw)
yline(4*95000 - h_tresh,'r--','LineWidth',lw)
title('Eye Gesture Detection')
moves = [2.6073 7.05845 11.6414 15.7006 9.28996 13.8849];
returns = [3.6192 8.06223 12.6452 16.7043 9.69387 14.2889];
for i = 1:6
    if i < 5
        my_color = '#efed83';
    else
        my_color = '#61cd54';
    end
    v = [moves(i) -1/eps; returns(i) -1/eps; 
        returns(i) 1/eps; moves(i) 1/eps];
    patch('Faces',f,'Vertices',v,'FaceColor',my_color,'EdgeColor','none', ...
        'FaceAlpha',0.3);
end
xlabel('Time (s)')
ylabel('Channel')
box on 
set(gca,'fontsize',fontsize)

dcaro_stacked([EOG; 0.5e4*my_coords; 0.5e4*blinks],'fs',250,'labels',{'Derecha','Izquierda','Arriba','Abajo','Posición X','Posición Y','Parpadeos'}, ...
    'lw',lw,'color','k','scalecol','r','scale',10000)
title('Señal de EOG y gestos oculares')
xlabel('Tiempo (s)')
ylabel('Canal')
box on

% moves = [2.6073 7.05845 11.6414 15.7006 9.28996 13.8849];
% returns = [3.6192 8.06223 12.6452 16.7043 9.69387 14.2889];
% for i = 1:6
%     if i < 5
%         my_color = '#efed83';
%     else
%         my_color = '#61cd54';
%     end
%     v = [moves(i) -1/eps; returns(i) -1/eps; 
%         returns(i) 1/eps; moves(i) 1/eps];
%     patch('Faces',f,'Vertices',v,'FaceColor',my_color,'EdgeColor','none', ...
%         'FaceAlpha',0.3);
% end

%% Metrics
clear
clc
close all
fontsize = 12;

S1T = [238 83 59 64 264];
S1G1 = [161 59 47 43 177];
S1G2 = [100 44 26 27 115];
P1 = S1G2./S1G1;
E1 = S1G1./S1T;
R1 = S1G2./S1T;

S2T = [842 393 99 105 627];
S2G1 = [492 228 52 55 331];
S2G2 = [382 132 28 38 210];
P2 = S2G2./S2G1;
E2 = S2G1./S2T;
R2 = S2G2./S2T;

S3T = [238 89 31 29 230];
S3G1 = [149 56 24 23 159];
S3G2 = [114 46 21 16 104];
P3 = S3G2./S3G1;
E3 = S3G1./S3T;
R3 = S3G2./S3T;

S4T = [394 235 64 88 593];
S4G1 = [210 114 44 55 327];
S4G2 = [79 57 23 28 107];
P4 = S4G2./S4G1;
E4 = S4G1./S4T;
R4 = S4G2./S4T;

figure
b = bar(100*[mean(P1) mean(P2) mean(P3) mean(P4)]);
hatchfill2(b,'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
b.BarWidth = 0.75;
b.FaceColor = 'flat';
b.CData(1,:) = [120 120 120]/255;
b.CData(2,:) = [120 120 120]/255;
b.CData(3,:) = [120 120 120]/255;
b.CData(4,:) = [120 120 120]/255;
ylim([30 90])
title('Precisión por participante')
ylabel('Precisión (%)')
xlabel('Participante')

% figure
% b = bar([mean(E1) mean(E2) mean(E3) mean(E4)]);
% hatchfill2(b,'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
% b.BarWidth = 0.75;
% b.FaceColor = 'flat';
% b.CData(1,:) = [120 120 120]/255;
% b.CData(2,:) = [120 120 120]/255;
% b.CData(3,:) = [120 120 120]/255;
% b.CData(4,:) = [120 120 120]/255;
% ylim([0 1])
% title('Gestos por segundo por participante')
% ylabel('Gestos realizados por segundo')
% xlabel('Participante')
% 
% figure
% b = bar([mean(R1) mean(R2) mean(R3) mean(R4)]);
% hatchfill2(b,'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
% b.BarWidth = 0.75;
% b.FaceColor = 'flat';
% b.CData(1,:) = [120 120 120]/255;
% b.CData(2,:) = [120 120 120]/255;
% b.CData(3,:) = [120 120 120]/255;
% b.CData(4,:) = [120 120 120]/255;
% ylim([0 0.7])
% title('Reconocimientos por segundo por participante')
% ylabel('Gestos reconocidos por segundo')
% xlabel('Participante')

figure 
b = bar([mean(E1) mean(R1); mean(E2) mean(R2); mean(E3) mean(R3); mean(E4) mean(R4)]);
hatchfill2(b(1),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
hatchfill2(b(2),'single','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
b(1).FaceColor = [120 120 120]/255;
b(2).FaceColor = [160 160 160]/255;

titles = cellstr(["Gestos realizados"; "Gestos reconocidos"]);
[legend_h, object_h, plot_h, text_str] = legendflex(b,titles, 'Padding', ...
    [2, 2, 10], 'FontSize', 10, 'Location', 'NorthEast');
hatchfill2(object_h(3), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[120 120 120]/255); 
hatchfill2(object_h(4), 'single', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[160 160 160]/255); 

ylim([0 1])
title('Gestos por segundo por participante')
ylabel('Gestos por segundo')
xlabel('Participante')

Ps = 100*[P1; P2; P3; P4];
figure
b = boxchart(Ps);
title('Precisión por frase')
b.BoxFaceColor = 'k';
xlabel('Frase')
ylabel('Precisión (%)')
box on

Ts = [S1T; S2T; S3T; S4T];
figure
b = boxchart(Ts);
title('Tiempo de escritura por frase')
b.BoxFaceColor = 'k'; 
xlabel('Frase')
ylabel('Tiempo (s)')
box on

my_Ts = reshape(Ts,[1, numel(Ts)]);
my_x = min(my_Ts):0.1:max(my_Ts);
G1s = [S1G1; S2G1; S3G1; S4G1];
my_G1s = reshape(G1s,[1, numel(G1s)]);
G1s_fit = [ones(size(my_Ts)); my_Ts]'\my_G1s';
my_y1 = my_x*G1s_fit(2);

G2s = [S1G2; S2G2; S3G2; S4G2];
my_G2s = reshape(G2s,[1, numel(G2s)]);
G2s_fit = [ones(size(my_Ts)); my_Ts]'\my_G2s';
my_y2 = my_x*G2s_fit(2);

figure
hold on
plot(my_Ts, my_G1s,'*','MarkerSize',8,'LineWidth',1.5,'Color',[150 0 0]/255)
p1 = plot(my_x, my_y1 + G1s_fit(1),'LineStyle',"--",'Color',[150 0 0]/255,'LineWidth',1.5);

plot(my_Ts, my_G2s,'hexagram','MarkerSize',5,'LineWidth',1.5,'Color',[0 100 150]/255)
p2 = plot(my_x, my_y2 + G2s_fit(1),'LineStyle',"--",'Color',[0 100 150]/255,'LineWidth',1.5);

legend([p1 p2],'Gestos realizados','Gestos reconocidos')
grid on
box on
title('Gestos por tiempo de escritura')
xlabel('Tiempo de escritura (s)')
ylabel('Número de gestos')

%% Metrics EN
clear
clc
close all
fontsize = 12;

S1T = [238 83 59 64 264];
S1G1 = [161 59 47 43 177];
S1G2 = [100 44 26 27 115];
P1 = S1G2./S1G1;
E1 = S1G1./S1T;
R1 = S1G2./S1T;

S2T = [842 393 99 105 627];
S2G1 = [492 228 52 55 331];
S2G2 = [382 132 28 38 210];
P2 = S2G2./S2G1;
E2 = S2G1./S2T;
R2 = S2G2./S2T;

S3T = [238 89 31 29 230];
S3G1 = [149 56 24 23 159];
S3G2 = [114 46 21 16 104];
P3 = S3G2./S3G1;
E3 = S3G1./S3T;
R3 = S3G2./S3T;

S4T = [394 235 64 88 593];
S4G1 = [210 114 44 55 327];
S4G2 = [79 57 23 28 107];
P4 = S4G2./S4G1;
E4 = S4G1./S4T;
R4 = S4G2./S4T;

figure
b = bar(100*[mean(P1) mean(P2) mean(P3) mean(P4)]);
hatchfill2(b,'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
b.BarWidth = 0.75;
b.FaceColor = 'flat';
b.CData(1,:) = [120 120 120]/255;
b.CData(2,:) = [120 120 120]/255;
b.CData(3,:) = [120 120 120]/255;
b.CData(4,:) = [120 120 120]/255;
ylim([30 90])
title('Accuracy per Participant')
ylabel('Accuracy (%)')
xlabel('Participant')
set(gca,'fontsize',fontsize)

figure 
b = bar([mean(E1) mean(R1); mean(E2) mean(R2); mean(E3) mean(R3); mean(E4) mean(R4)]);
hatchfill2(b(1),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
hatchfill2(b(2),'single','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
b(1).FaceColor = [120 120 120]/255;
b(2).FaceColor = [160 160 160]/255;

titles = cellstr(["Gestures made"; "Gestures detected"]);
[legend_h, object_h, plot_h, text_str] = legendflex(b,titles, 'Padding', ...
    [2, 2, 10], 'FontSize', 12, 'Location', 'NorthEast');
hatchfill2(object_h(3), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[120 120 120]/255); 
hatchfill2(object_h(4), 'single', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[160 160 160]/255); 

ylim([0 1])
title('Gestures per Second per Participant')
ylabel('Gestures per Second')
xlabel('Participant')
set(gca,'fontsize',fontsize)

Ps = 100*[P1; P2; P3; P4];
figure
b = boxchart(Ps);
title('Accuracy per Phrase')
b.BoxFaceColor = 'k';
xlabel('Phrase')
ylabel('Accuracy (%)')
box on
set(gca,'fontsize',fontsize)

Ts = [S1T; S2T; S3T; S4T];
figure
b = boxchart(Ts);
title('Typing Time per Phrase')
b.BoxFaceColor = 'k'; 
xlabel('Phrase')
ylabel('Time (s)')
box on
set(gca,'fontsize',fontsize)

my_Ts = reshape(Ts,[1, numel(Ts)]);
my_x = min(my_Ts):0.1:max(my_Ts);
G1s = [S1G1; S2G1; S3G1; S4G1];
my_G1s = reshape(G1s,[1, numel(G1s)]);
G1s_fit = [ones(size(my_Ts)); my_Ts]'\my_G1s';
my_y1 = my_x*G1s_fit(2);

G2s = [S1G2; S2G2; S3G2; S4G2];
my_G2s = reshape(G2s,[1, numel(G2s)]);
G2s_fit = [ones(size(my_Ts)); my_Ts]'\my_G2s';
my_y2 = my_x*G2s_fit(2);

g_made = [S1G1; S2G1; S3G1; S4G1]';
g_detected = [S1G2; S2G2; S3G2; S4G2]';

acc1 = mean(g_detected./g_made);
acc2 = mean(acc1);

%% simulated acc (dogshit work)
clear
clc
close all
fontsize = 12;d

lat = 1;
accs = [1 0.9 0.8 0.7];
t = @(gestures) lat*(gestures'./accs);

g1 = [49 24 16 13 59];
t1 = t(g1);

g2 = [49 23 16 19 57];
t2 = t(g2);

figure
b = bar(t1);
hatchfill2(b(1),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
hatchfill2(b(2),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
hatchfill2(b(3),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
hatchfill2(b(4),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
b(1).FaceColor = [100 100 100]/255;
b(2).FaceColor = [120 120 120]/255;
b(3).FaceColor = [140 140 140]/255;
b(4).FaceColor = [160 160 160]/255;

titles = cellstr(["100%";"90%";"80%";"70%"]);
[legend_h, object_h, plot_h, text_str] = legendflex(b,titles, 'Padding', ...
    [2, 2, 10], 'FontSize', 12, 'Location', 'north','buffer',[-170 -10]);
hatchfill2(object_h(5), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[100 100 100]/255); 
hatchfill2(object_h(6), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[120 120 120]/255); 
hatchfill2(object_h(7), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[140 140 140]/255); 
hatchfill2(object_h(8), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[160 160 160]/255); 

title('Typing Time per Phrase with Circular Layout')
xlabel('Phrase')
ylabel('Time (s)')
ylim([0 90])
set(gca,'fontsize',fontsize)


figure
b = bar(t2);
hatchfill2(b(1),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
hatchfill2(b(2),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
hatchfill2(b(3),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
hatchfill2(b(4),'cross','HatchAngle',45,'HatchDensity',30,'HatchColor',[10 10 10]/255,'HatchLineWidth',0.5);
b(1).FaceColor = [100 100 100]/255;
b(2).FaceColor = [120 120 120]/255;
b(3).FaceColor = [140 140 140]/255;
b(4).FaceColor = [160 160 160]/255;

titles = cellstr(["100%";"90%";"80%";"70%"]);
[legend_h, object_h, plot_h, text_str] = legendflex(b,titles, 'Padding', ...
    [2, 2, 10], 'FontSize', 12, 'Location', 'north','buffer',[-170 -10]);
hatchfill2(object_h(5), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[100 100 100]/255); 
hatchfill2(object_h(6), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[120 120 120]/255); 
hatchfill2(object_h(7), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[140 140 140]/255); 
hatchfill2(object_h(8), 'cross', 'HatchAngle', 45, 'HatchDensity', 8, 'HatchColor', 'black','FaceColor',[160 160 160]/255); 

title('Typing Time per Phrase with Traditional Layout')
xlabel('Phrase')
ylabel('Time (s)')
ylim([0 90])
set(gca,'fontsize',fontsize)
