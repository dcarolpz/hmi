% >> RT6
% 
% This script uses the output of EOG_EyeTracker 4_3 and the data captured 
% using the BrainVision Recorder software to write a .csv file with synced
% data that will be used to train a Neural Network capable of predicting
% the directions of eye movements. 
% _________________________________________________________________________
% 
% Started: 14-May-2025
% Last edited: 14-May-2025
% by: dcaro, Tecnológico de Monterrey.
%     HMI project.

clear
clc
close all
fs = 1000;
save_data = 'no';
filename = 'EOGNET2_Train2';

%__________________________________________________________________________
% 1. Import and combine target positions
% 1.1. Load files saved from "EOG_EyeTracker4_3"
subjects = dir('*B*.mat');
targets = struct;
total_length = 0;
lengths = zeros(1,size(subjects,1));

for i = 1:size(subjects,1)    
    load(subjects(i).name)
    h_true = h_true(3150:end);
    v_true = v_true(3150:end);

    targets(i).h_true = h_true;
    targets(i).v_true = v_true;   
    if length(h_true) ~= length(v_true)
        error('Length of h_true & v_true must be equal')
    else
        lengths(i) = length(h_true); 
        total_length = total_length + lengths(i);
    end
end

% 1.2. Combine all positions into a single vector
full_x = zeros(1,total_length);
full_y = zeros(1,total_length);
start = 1;
for i = 1:size(targets,2)
    full_x(start:start+lengths(i)-1) = targets(i).h_true;
    full_y(start:start+lengths(i)-1) = targets(i).v_true;
    start = start + lengths(i);
end
n = i;

%__________________________________________________________________________
% 2. Import EOG data
% 2.1. Get directory
EOGs = cell(n,1);
bv_files = dir('*B*.vhdr');
if size(bv_files,1) ~= n
    error('Uneven number of target position files and EOG data files.')
end

% 2.2. Load files and pre-process
lo = 0.1;           % Highpass cutoff frequency
hi = 40;            % Lowpass cutoff frequency
[A,B,C,D] = butter(2,[lo hi]/(fs/2));
[sos,g] = ss2sos(A,B,C,D);
path = pwd;
for i = 1:n
    EOGs{i} = pop_loadbv(path,bv_files(i).name); 
    record_start = EOGs{i}.event(2).latency-300;
    if i == 4; record_start = record_start + 7200; end
    EOGs{i} = pop_select(EOGs{i},'time',[record_start record_start+lengths(i)]/fs);
    EOGs{i} = pop_reref(EOGs{i},[]);
    EOGs{i} = filtfilt(sos,g,EOGs{i}.data')';
    EOGs{i} = EOGs{i}(1:4,:);
end

% Combine EOG records in a single matrix
try
    full_EOG = zeros(4,total_length+n);
    start = 1;
    for i = 1:size(EOGs,1)
        full_EOG(:,start:start+lengths(i)) = EOGs{i};
        start = start + lengths(i);
    end
    full_EOG = full_EOG(:,1:total_length);
    new_total_length = total_length;
catch
    new_lengths = cellfun(@(x) size(x,2),EOGs);
    new_total_length = sum(new_lengths);
    full_EOG = zeros(4,new_total_length+n);
    for i = 1:size(EOGs,1)
        full_EOG(:,start:start+new_lengths(i)-1) = EOGs{i};
        start = start + new_lengths(i);
    end
    full_EOG = full_EOG(:,1:new_total_length);
end

%__________________________________________________________________________
% 3. Manage Eye Blinks (insane part)
% 3.1. Get the derivative of the signal to detect Eye Blinks
EOG_diff = full_EOG;
for i = 1:size(EOG_diff,1)
    for k = 2:size(EOG_diff,2)-1   
        EOG_diff(i,k) = (full_EOG(i,k+1)-full_EOG(i,k))./(1/fs); 
    end 
end
norm_diff = [EOG_diff(2,:)-EOG_diff(1,:);EOG_diff(3,:)-EOG_diff(4,:)];
% norm_diff is the normalized derivative of the EOG signal.

% 3.2. Find potential blinks in the EOG signal using its derivative
% First we need to detect peaks in the derivative of the signal and then
% identify eye blinks based on the difference in time of these peaks.
% For that reason, lets create a first treshold to detect all peaks.
% Threshold established at 2 std of the vertical signal.
tresh = 2*std(norm_diff(2,:));

% Find times when blinks occur
% We do this for both the positive and negative peaks. 
[ypeaks_pos,t_ypeaks_pos] = findpeaks(norm_diff(2,:),'MinPeakHeight',tresh);
[ypeaks_neg,t_ypeaks_neg] = findpeaks(-norm_diff(2,:),'MinPeakHeight',tresh);

ypeaks(t_ypeaks_pos) = ypeaks_pos;
ypeaks(t_ypeaks_neg) = -ypeaks_neg;
ypeaks(ypeaks == 0) = [];
t_ypeaks = sort([t_ypeaks_pos,t_ypeaks_neg])/fs;

% 3.3. Define Eye Blinks in terms of the derivative of the signal
% Ok, at this point, we have succesfully detected every peak in the signal.
% t_ypeaks contains the times when both type of peaks (positive and
% negative ocurr). After that, we will identify eyeblinks using the
% following statement:
%
%       If time between peaks (positives & negatives) is less than 250 ms
%       and more than 25 ms (in vertical channel), then we have an eyeblink.
%
%       In other words...
%       If a shift in polarity lasts at least 25 ms but less than 250 ms, 
%       we have a potential eye blink.
%
% The parameters can be changed in the first "if" statement in the for loop
% below: --------------------------------------------
norm_diff_win = cell(size(t_ypeaks,2),1);       %   |
single_blinks = cell(size(t_ypeaks,2),1);       %   |
my_r = cell(size(t_ypeaks,2),1);                %   |
blinks = zeros(size(t_ypeaks,2),1);             %   |
for i = 2:size(t_ypeaks,2)                      %   |
    my_diff = t_ypeaks(i) - t_ypeaks(i-1);      %   |
    if my_diff < 0.250 && my_diff > 0.025       % <-|  Here!!
        if sign(ypeaks(i-1)) == 1 && sign(ypeaks(i)) == -1
            % Start second validation
            norm_diff_win{i-1} = norm_diff(2,fix(fs*(t_ypeaks(i-1))):fix(fs*(t_ypeaks(i))));
            my_x = 1:length(norm_diff_win{i-1});
            p = polyfit(my_x,norm_diff_win{i-1},1);
            y_fit = polyval(p, my_x); 
            SS_res = sum((norm_diff_win{i-1} - y_fit).^2);  
            SS_tot = sum((norm_diff_win{i-1} - mean(norm_diff_win{i-1})).^2);
            my_r{i-1} = 1 - (SS_res / SS_tot);  
            if my_r{i-1} > 0.4 
                blinks([i-1,i]) = 1;
            end
        end
    end   
end
blinks_full = zeros(length(EOG_diff(1,:)),1);
blinks_full(round(fs*t_ypeaks)) = blinks;

% This portion of code is somewhat complex. I'll do my best to explain.
% First, I defined a blink as a change in polarity in the vertical channel
% longer than 25 ms and shorter than 250 ms. Using this method, we get an
% accurate estimation, but some eye movements get mistaken as blinks. 
% 
% To fix that, I am obtaining the R squared value of a line fitted to the
% derivative of the EOG signal in the window of an eye blink detected with 
% the conditions mentioned before. If this R squared value is greater than
% 0.4, we have an eyeblink. Else, we have a movement mistaken by an eye
% blink. (0.4 was based on trial and error)
% 
%       To visualize this statement, have 'S003' as your current folder, 
%       add a breakpoint before clearing most variables and do:
%           >> figure; plot(norm_diff_win{11}) <----- Real Eye Blink.
%           >> figure; plot(norm_diff_win{49}) <---- Fake Eye Blink.
% 
% At this point, we must have a vector the size of our signal full of
% zeros, except for when shifts in polarity occur
% 
%       To visualize, do:
%           >> figure; stem(blinks_full)
%
% We now need to make the pulses into steps (rectangle function).

% blink_ids = find(~cellfun(@isempty, norm_diff_win));
% for i = 2:2:length(blink_ids)-1
%     if t_ypeaks(blink_ids(i)) > 547
%         a = 'stop';       
%     end
%     my_diff2 = t_ypeaks(blink_ids(i+1)) - t_ypeaks(blink_ids(i));
%     if my_diff2 < 0.05 || my_diff2 > 0.5
%         blinks([blink_ids(i+1),blink_ids(i+1)+1]) = 0;
%     end
% end

true_blinks_ids = find(blinks == 1);
blink_times = cell(length(true_blinks_ids)/2,1);
for i = 1:(length(true_blinks_ids)/2)
    blink_times{i} = round(fs*t_ypeaks(true_blinks_ids((2*i)-1)))-150:round(fs*t_ypeaks(true_blinks_ids((2*i))))+150;
    blinks_full(blink_times{i}) = 1;
end
% Before getting the final eyeblink detection, we remove any blink that was
% detected during an eye movement in the y axis. Finally, resulting blinks
% shorter than 50 ms are removed as well.

%__________________________________________________________________________
% 4. Visualize data that will be used to train NN
% 4.1. Scale data.
full_EOG = full_EOG(:,1:new_total_length);
full_x = full_x(1:new_total_length);
full_y = full_y(1:new_total_length);
blinks_full = blinks_full(1:new_total_length)';

N_full_EOG = (full_EOG - mean(full_EOG, 2))./std(full_EOG, 0, 2);
N_full_x = sign(full_x);
N_full_y = sign(full_y);
right = N_full_x > 0;
left = N_full_x < 0;
up = N_full_y > 0;
down = N_full_y < 0;

my_mat = single([N_full_EOG;right;left;up;down;blinks_full])';
dcaro_stacked(my_mat','fs',fs,'labels',{'Right','Left','Top','Bottom','Right','Left','Up','Down','Blinks'}, ...
    'scale',7,'scalecol','none')
home
fprintf('Arranged data for training. \n')

%__________________________________________________________________________
% 5. Save data to train NN in python
if strcmp(save_data,'yes')
    writematrix(my_mat,[filename '.csv'])   
    fprintf('Data was saved gg. \n')
else
    fprintf('Data was not saved. \n')
end

%% my_mat processing 
% to replicate in real-time in python script
    % 1. CAR.
    % 2. BP [0.1 - 40] Hz. 
    % 3. Standardization ((data - mean) / std)