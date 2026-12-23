/* Client-side WebGL avatars: GLB meshes + baked skeletal animations + interactive scenes (three.js r128). */
(function (root) {
  'use strict';
  var MODEL_VERSION = '';
  try {
    var buildMeta = document.querySelector('meta[name="mateo-build"]');
    MODEL_VERSION = buildMeta ? String(buildMeta.content || '') : '';
  } catch (e) {}
  function avatarModelUrl(avatar, outfit, context) {
    var query = MODEL_VERSION ? ('?v=' + encodeURIComponent(MODEL_VERSION)) : '';
    if (context) query += (query ? '&' : '?') + 'context=' + encodeURIComponent(context);
    return '/api/avatar/3d/model/' + encodeURIComponent(avatar) + '/' + encodeURIComponent(outfit) + query;
  }
  function urlOutfit(url) {
    var m = String(url || '').split('?')[0].match(/\/api\/avatar\/3d\/model\/[^/]+\/([^/]+)$/);
    return m ? m[1] : '';
  }
  var SRC_REST = {"rot":{"b__L_Prop__":[-0.0,-0.0,-0.70711,0.70711],"b__R_Prop__":[-0.0,-0.0,-0.70711,0.70711],"b__L_Anus__":[-0.17114,0.03383,0.19093,0.96598],"b__Low_Anus":[-0.17114,0.03383,0.19093,0.96598],"b__R_Anus__":[-0.17114,0.03383,0.19093,0.96598],"b__Up_Anus":[-0.17114,0.03383,0.19093,0.96598],"b__Anus":[0.42102,0.01798,-0.19307,0.88608],"b__L_Butt__":[0.24726,-0.00322,0.0126,0.96886],"b__L_Toe__":[0.0,-0.0,0.37188,0.92828],"b__L_Foot__":[-0.23698,-0.06857,-0.26937,0.9309],"b__L_frontCalfTarget_slot":[-0.18667,-0.1613,-0.63361,0.73327],"b__L_inCalfTarget_slot":[-0.18667,-0.1613,-0.63361,0.73327],"b__L_KneeTarget_slot":[-0.18667,-0.1613,-0.63361,0.73327],"b__L_Calf__":[0.30414,0.05529,0.6521,0.69225],"b__L_LegExportPole__":[0.16381,-0.00662,0.03986,0.98566],"b__L_outThighTarget_slot":[0.16381,-0.00662,0.03986,0.98566],"b__L_Skirt__":[0.16481,-0.00636,0.03839,0.98556],"b__L_ThighFrontTarget_slot":[0.16381,-0.00662,0.03986,0.98566],"b__L_ThighTwist__":[0.16381,-0.00662,0.03986,0.98566],"b__L_Thigh__":[0.08505,0.01104,-0.02509,0.996],"b__L_ThighTarget_slot":[0.26501,0.0,-0.0,0.96424],"b__Penis_Tip":[0.0,-0.0,-0.7941,0.60778],"b__Penis_Mid01":[0.0,0.0,-0.0062,0.99998],"b__Penis_Mid":[-0.0,-0.0,0.01886,0.99982],"b__Penis_Base01":[-0.0,0.0,0.02594,0.99966],"b__Penis_Base":[0.16907,-0.20407,0.74252,0.61517],"b__Low_Vagina__":[-0.0,-0.70711,0.70711,0.0],"b__Penis_L_Testicle":[-0.0,-0.70711,0.70711,0.0],"b__Penis_R_Testicle":[-0.0,-0.70711,0.70711,0.0],"b__Up_Vagina__":[-0.0,-0.70711,0.70711,0.0],"b__Penis_Testicles":[-0.0,-0.86922,0.49443,0.0],"b__R_Butt__":[0.28263,-0.00367,0.01244,0.95914],"b__R_Toe__":[-0.0,0.0,0.37188,0.92828],"b__R_Foot__":[0.24724,0.07137,-0.26799,0.92842],"b__R_frontCalfTarget_slot":[0.19482,0.16812,-0.63132,0.73158],"b__R_inCalfTarget_slot":[0.19482,0.16812,-0.63132,0.73158],"b__R_KneeTarget_slot":[0.19482,0.16812,-0.63132,0.73158],"b__R_Calf__":[-0.31191,-0.06239,0.65102,0.6892],"b__R_LegExportPole__":[-0.16384,0.00662,0.03985,0.98566],"b__R_outThighTarget_slot":[-0.16384,0.00662,0.03985,0.98566],"b__R_Skirt__":[-0.16484,0.00636,0.03838,0.98555],"b__R_ThighFrontTarget_slot":[-0.16384,0.00662,0.03985,0.98566],"b__R_ThighTwist__":[-0.16384,0.00662,0.03985,0.98566],"b__R_Thigh__":[0.43596,0.00333,-0.02723,0.89955],"b__R_ThighTarget_slot":[0.26501,0.0,-0.0,0.96424],"b__Pelvis__":[0.96424,-0.0,-0.0,0.26501],"b__L_backBellyTarget_slot":[-0.23709,0.20179,0.61592,0.72368],"b__L_BellyTarget_slot":[-0.23709,0.20179,0.61592,0.72368],"b__L_frontBellyTarget_slot":[-0.23709,0.20179,0.61592,0.72368],"b__L_lowBackTarget_slot":[-0.23709,0.20179,0.61592,0.72368],"b__R_backBellyTarget_slot":[-0.23709,0.20179,0.61592,0.72368],"b__R_BellyTarget_slot":[-0.23709,0.20179,0.61592,0.72368],"b__R_frontBellyTarget_slot":[-0.23709,0.20179,0.61592,0.72368],"b__R_lowBackTarget_slot":[-0.23709,0.20179,0.61592,0.72368],"b__L_carry_slot":[0.06815,0.16041,-0.90629,0.38505],"b__R_carry_slot":[0.06815,0.16041,-0.90629,0.38505],"b__Carry__":[0.01456,0.38812,-0.89001,0.23884],"b__L_breastTarget_slot":[-0.04071,-0.0684,-0.8566,0.50981],"b__CAS_L_Breast__":[0.03301,0.15485,-0.9822,0.10107],"b__R_breastTarget_slot":[0.04071,0.0684,-0.85658,0.50984],"b__CAS_R_Breast__":[0.01655,0.30875,-0.94519,0.10499],"b__L_BackTarget_slot":[0.1871,-0.14029,0.58327,0.77789],"b__L_frontTorsoTarget_slot":[0.1871,-0.14029,0.58327,0.77789],"b__L_sideBackTorsoTarget_slot":[0.1871,-0.14029,0.58327,0.77789],"b__R_BackTarget_slot":[0.1871,-0.14029,0.58327,0.77789],"b__R_frontTorsoTarget_slot":[0.1871,-0.14029,0.58327,0.77789],"b__R_sideBackTorsoTarget_slot":[0.1871,-0.14029,0.58327,0.77789],"b__L_ArmExportPole__":[0.1297,-0.00321,0.02449,0.99124],"b__L_chestTarget_slot":[0.1297,-0.00321,0.02449,0.99124],"b__L_ShoulderTarget_slot":[0.24988,-0.0249,0.09599,0.96319],"b__L_Elbow__":[0.33864,-0.01064,0.02953,0.94039],"b__L_ForearmTarget_slot":[0.33864,-0.01064,0.02953,0.94039],"b__L_Bracelet_slot":[0.09129,-9e-05,0.00102,0.99582],"b__L_ForearmTwist__":[0.25139,-0.01305,0.02742,0.96741],"b__L_Index2__":[-0.0,-0.0,0.0,1],"b__L_Index1__":[0.0,-0.0,-0.0,1],"b__L_Index0__":[0.42795,0.07099,-0.12979,0.89162],"b__L_Mid2__":[0.0,0.0,0.0,1],"b__L_Mid1__":[0.0,0.0,-0.0,1],"b__L_Mid0__":[0.45237,0.06085,-0.11862,0.88181],"b__L_Pinky2__":[-0.0,0.0,-0.0,1],"b__L_Pinky1__":[-0.0,-0.0,0.0,1],"b__L_Pinky0__":[0.45838,0.06364,-0.12636,0.87742],"b__L_Ring2__":[0.0,-0.0,-0.0,1],"b__L_Ring1__":[0.12499,-0.03802,0.28853,0.94852],"b__L_Ring_slot":[0.12499,-0.03802,0.28853,0.94852],"b__L_Ring0__":[0.3067,0.23329,-0.33736,0.8589],"b__L_Stigmata":[0.45142,0.06752,-0.13163,0.87996],"b__L_Thumb2__":[-3e-05,-0.0,1e-05,1],"b__L_Thumb1__":[1e-05,0.0,2e-05,1],"b__L_Thumb0__":[0.08006,0.4722,0.15631,0.86382],"b__L_Hand__":[-0.00728,0.38654,0.59948,0.70083],"b__L_Forearm__":[-0.20604,-0.02402,0.04575,0.97718],"b__L_outShortSleeve_slot":[0.13734,-0.00408,0.02942,0.99008],"b__L_ShoulderTwist__":[0.13753,-0.01085,0.02848,0.99003],"b__L_UpperArm__":[0.48191,0.03723,0.05918,0.87343],"b__L_Clavicle__":[0.59474,0.14412,0.08817,0.78597],"b__L_HandDangle_slot":[0.1297,-0.00321,0.02449,0.99124],"b__L_shoulderbladeTarget_slot":[0.1297,-0.00321,0.02449,0.99124],"b__backNeck_slot":[0.0,-0.0,0.81494,0.57955],"b__CAS_Glasses__":[-0.0,-0.0,-0.71142,0.70276],"b__L_Eye__":[-0.0,-0.0,-0.0,1],"b__L_LoLid__":[-0.0,-0.0,-0.0,1],"b__L_UpLid__":[-0.0,-0.0,-0.0,1],"b__CAS_L_EyeScale__":[0.31036,-0.31066,0.65294,0.61712],"b__L_InBrow__":[0.30359,-0.31779,0.6495,0.62048],"b__L_MidBrow__":[0.30359,-0.31779,0.6495,0.62048],"b__L_OutBrow__":[0.30359,-0.31779,0.6495,0.62048],"b__CAS_L_EyeArea__":[-0.01273,-0.43931,0.89787,0.02602],"b__CAS_L_Nostril__":[-0.0,-0.0,-0.36861,0.92959],"b__CAS_NoseBridge__":[-0.0,-0.0,-0.36861,0.92959],"b__CAS_NoseTip__":[-0.0,-0.0,-0.36861,0.92959],"b__CAS_R_Nostril__":[-0.0,-0.0,-0.36861,0.92959],"b__CAS_NoseArea__":[0.0,0.0,-0.40229,0.91551],"b__R_Eye__":[-0.0,0.0,-0.0,1],"b__R_LoLid__":[-0.0,0.0,-0.0,1],"b__R_UpLid__":[-0.0,0.0,-0.0,1],"b__CAS_R_EyeScale__":[-0.31037,0.31066,0.65294,0.61712],"b__R_InBrow__":[-0.30359,0.31779,0.6495,0.62048],"b__R_MidBrow__":[-0.30359,0.31779,0.6495,0.62048],"b__R_OutBrow__":[-0.30359,0.31779,0.6495,0.62048],"b__CAS_R_EyeArea__":[0.01273,0.43932,0.89787,0.02602],"b__L_Mouth__":[-0.19255,-0.18701,-0.67114,0.69103],"b__L_UpLip__":[-0.19255,-0.18701,-0.67114,0.69103],"b__mouth_slot":[-0.19255,-0.18701,-0.67114,0.69103],"b__R_Mouth__":[-0.19255,-0.18701,-0.67114,0.69103],"b__R_UpLip__":[-0.19255,-0.18701,-0.67114,0.69103],"b__UpLip__":[-0.19255,-0.18701,-0.67114,0.69103],"b__CAS_UpperMouthArea__":[0.26836,-0.00556,-0.01996,0.9631],"b__CAS_Chin__":[-0.0,0.0,-0.78068,0.62493],"b__CAS_JawComp__":[-0.70289,0.7113,0.0,0.0],"b__L_LoLip__":[0.06313,0.06678,-0.72363,0.68405],"b__LoLip__":[0.06313,0.06678,-0.72363,0.68405],"b__R_LoLip__":[0.06313,0.06678,-0.72363,0.68405],"b__CAS_LowerMouthArea__":[0.75573,-0.6484,-0.05984,0.06975],"b__Tounge__3":[0.71971,-0.69428,-0.0,0.0],"b__Tounge__2":[-0.04103,0.99916,0.0,0.0],"b__Tounge__1":[-0.79125,0.61149,0.0,0.0],"b__Jaw__":[0.77307,-0.63432,0.0,0.0],"b__L_Cheek__":[-0.0,-0.0,-0.71142,0.70276],"b__L_Earring_slot":[-0.0,-0.0,-0.71142,0.70276],"b__L_Squint__":[-0.0,-0.0,-0.71142,0.70276],"b__R_Cheek__":[-0.0,-0.0,-0.71142,0.70276],"b__R_Earring_slot":[-0.0,-0.0,-0.71142,0.70276],"b__R_Squint__":[-0.0,-0.0,-0.71142,0.70276],"b__Head__":[-0.0,0.0,0.99857,0.05352],"b__Neck_slot":[0.0,-0.0,0.81494,0.57955],"b__Neck__":[0.10802,0.07187,-0.54929,0.8255],"b__R_ArmExportPole__":[0.1297,-0.00321,0.02449,0.99124],"b__R_chestTarget_slot":[0.1297,-0.00321,0.02449,0.99124],"b__R_ShoulderTarget_slot":[-0.24988,0.0249,0.09599,0.96319],"b__R_Elbow__":[-0.33863,0.01045,0.02902,0.94041],"b__R_ForearmTarget_slot":[-0.33863,0.01045,0.02902,0.94041],"b__R_Bracelet_slot":[-0.0913,0.0001,0.00111,0.99582],"b__R_ForearmTwist__":[-0.25137,0.01279,0.02684,0.96743],"b__R_Index2__":[0.0,-0.0,0.0,1],"b__R_Index1__":[0.0,0.0,-6e-05,1],"b__R_Index0__":[-0.42795,-0.071,-0.12982,0.89161],"b__R_Mid2__":[0.0,0.0,-0.0,1],"b__R_Mid1__":[0.0,0.0,-2e-05,1],"b__R_Mid0__":[-0.45237,-0.06088,-0.11867,0.8818],"b__R_Pinky2__":[0.0,-0.0,0.0,1],"b__R_Pinky1__":[0.0,-0.0,-7e-05,1],"b__R_Pinky0__":[-0.45838,-0.06366,-0.12641,0.87741],"b__R_Ring2__":[0.0,-0.0,0.0,1],"b__R_Ring1__":[-0.125,0.03804,0.28866,0.94848],"b__R_Ring_slot":[-0.125,0.03802,0.28853,0.94852],"b__R_Ring0__":[-0.30669,-0.23332,-0.3374,0.85887],"b__R_Stigmata":[-0.45142,-0.06755,-0.13168,0.87995],"b__R_Thumb2__":[-0.0,-0.0,0.0,1],"b__R_Thumb1__":[0.0,-0.0,-0.0,1],"b__R_Thumb0__":[-0.08009,-0.47223,0.15631,0.8638],"b__R_Hand__":[0.00683,-0.3868,0.59915,0.70097],"b__R_Forearm__":[0.20598,0.02417,0.04603,0.97717],"b__R_outShortSleeve_slot":[-0.13739,0.00403,0.02902,0.99008],"b__R_ShoulderTwist__":[-0.13758,0.01083,0.02807,0.99003],"b__R_UpperArm__":[-0.48188,-0.03701,0.05941,0.87343],"b__R_Clavicle__":[-0.37249,-0.16196,0.04812,0.91253],"b__R_HandDangle_slot":[0.1297,-0.00321,0.02449,0.99124],"b__R_shoulderbladeTarget_slot":[0.1297,-0.00321,0.02449,0.99124],"b__Spine2__":[0.09255,-0.17315,0.45156,0.87038],"b__Spine1__":[-0.52394,0.00497,0.06152,0.84952],"b__Spine0__":[0.23709,-0.20179,-0.61592,0.72368],"b__ROOT_bind__":[0,0.70711,0,0.70711],"b__ROOT__":[0,0,0,1]},"pos":{"b__L_Prop__":[0,0,0],"b__R_Prop__":[0,0,0],"b__L_Anus__":[0.0,0.0278,-0.02348],"b__Low_Anus":[-0.01324,0.03246,-0.01187],"b__R_Anus__":[0.0,0.03638,-0.0],"b__Up_Anus":[0.01434,0.03194,-0.01169],"b__Anus":[0.0294,0.13839,0.08228],"b__L_Butt__":[0.1,0.12914,-0.0],"b__L_Toe__":[-0.0,0.15957,-0.0],"b__L_Foot__":[0.41457,0.05338,-0.02906],"b__L_frontCalfTarget_slot":[0.13403,0.02798,-0.0148],"b__L_inCalfTarget_slot":[0.14791,0.01533,0.03903],"b__L_KneeTarget_slot":[-0.0,0.04215,-0.0],"b__L_Calf__":[-0.03908,0.45649,0.15604],"b__L_LegExportPole__":[-0.65913,0.44503,0.15212],"b__L_outThighTarget_slot":[0.0,0.25859,-0.0],"b__L_Skirt__":[0.0,0.0,-0.0],"b__L_ThighFrontTarget_slot":[-0.10338,0.2393,0.04818],"b__L_ThighTwist__":[0.0,0.0,-0.0],"b__L_Thigh__":[-0.0,0.12914,-0.0],"b__L_ThighTarget_slot":[0.0012,0.18367,-0.10984],"b__Penis_Tip":[0.0,0.04403,0.0],"b__Penis_Mid01":[-0.0,0.0421,-0.0],"b__Penis_Mid":[0.0,0.04014,0.0],"b__Penis_Base01":[-0.0,0.03603,0.0],"b__Penis_Base":[-0.114,0.16847,0.10017],"b__Low_Vagina__":[-0.0138,-0.0,-0.013],"b__Penis_L_Testicle":[0.0,0.013,0.0],"b__Penis_R_Testicle":[-0.0,-0.013,0.0],"b__Up_Vagina__":[0.0133,-0.0,0.013],"b__Penis_Testicles":[-0.093,0.18437,0.10963],"b__R_Butt__":[0.1,0.06168,0.11346],"b__R_Toe__":[-0.0,0.15957,0.0],"b__R_Foot__":[0.41449,0.05319,0.03049],"b__R_frontCalfTarget_slot":[0.13914,0.02813,0.01537],"b__R_inCalfTarget_slot":[0.14791,0.01636,-0.03858],"b__R_KneeTarget_slot":[-0.0,0.04194,-0.0],"b__R_Calf__":[-0.03908,0.45648,-0.15607],"b__R_LegExportPole__":[-0.65912,0.44503,-0.15216],"b__R_outThighTarget_slot":[-0.0,0.2586,-0.0],"b__R_Skirt__":[-0.0,-0.0,-0.0],"b__R_ThighFrontTarget_slot":[-0.12035,0.2389,-0.04508],"b__R_ThighTwist__":[-0.0,-0.0,-0.0],"b__R_Thigh__":[0.0,0.06168,0.11346],"b__R_ThighTarget_slot":[-0.00267,-0.00751,0.21479],"b__Pelvis__":[0,0.111,0],"b__L_backBellyTarget_slot":[-0.00102,0.09537,0.07565],"b__L_BellyTarget_slot":[-0.00915,-0.07182,0.10514],"b__L_frontBellyTarget_slot":[-0.00476,-0.00084,0.14132],"b__L_lowBackTarget_slot":[0.0,0.08069,0.0],"b__R_backBellyTarget_slot":[-0.001,-0.04359,-0.11366],"b__R_BellyTarget_slot":[-0.00918,-0.12165,0.03831],"b__R_frontBellyTarget_slot":[-0.00471,-0.13508,-0.04134],"b__R_lowBackTarget_slot":[0.0,0.02418,-0.07698],"b__L_carry_slot":[-0.0,0.20844,0.17582],"b__R_carry_slot":[-0.0,0.27268,0.0],"b__Carry__":[-0.0,-0.0,0.0],"b__L_breastTarget_slot":[0.0,0.03503,0.0],"b__CAS_L_Breast__":[-0.14846,-0.08035,0.04206],"b__R_breastTarget_slot":[0.0,0.03503,0.0],"b__CAS_R_Breast__":[-0.14846,-0.01305,-0.08975],"b__L_BackTarget_slot":[-0.0,0.06125,0.0846],"b__L_frontTorsoTarget_slot":[-0.03905,-0.1204,-0.00672],"b__L_sideBackTorsoTarget_slot":[0.0058,0.00705,0.13552],"b__R_BackTarget_slot":[-0.0,0.10444,0],"b__R_frontTorsoTarget_slot":[-0.03905,-0.07604,-0.09359],"b__R_sideBackTorsoTarget_slot":[0.00549,0.11355,-0.07476],"b__L_ArmExportPole__":[0.55297,-0.08084,0.3593],"b__L_chestTarget_slot":[-0.07524,0.00275,0.05427],"b__L_ShoulderTarget_slot":[-0.0,0.12812,-0.0],"b__L_Elbow__":[0.0,0.0,-0.0],"b__L_ForearmTarget_slot":[-0.0,0.06092,-0.0],"b__L_Bracelet_slot":[-0.0,0.12555,0.0],"b__L_ForearmTwist__":[-0.00886,0.1086,0.08986],"b__L_Index2__":[0.0,0.025,0],"b__L_Index1__":[0.0,0.044,-0.0],"b__L_Index0__":[0.02014,0.06944,0.03625],"b__L_Mid2__":[-0.0,0.029,0.0],"b__L_Mid1__":[-0.0,0.046,0.0],"b__L_Mid0__":[0.0236,0.05252,0.05101],"b__L_Pinky2__":[0.0,0.022,0],"b__L_Pinky1__":[0.0,0.04,0],"b__L_Pinky0__":[0.0201,0.01653,0.07093],"b__L_Ring2__":[-0.0,0.027,0.0],"b__L_Ring1__":[-0.0245,0.0353,0.00947],"b__L_Ring_slot":[-0.0,0.01328,-0.0],"b__L_Ring0__":[0.0234,0.03429,0.06342],"b__L_Stigmata":[-0.00392,0.03358,0.03087],"b__L_Thumb2__":[-0.0,0.039,-0.0],"b__L_Thumb1__":[-0.0,0.031,-0.0],"b__L_Thumb0__":[-0.0,0.03485,0.0],"b__L_Hand__":[-0.01802,0.22085,0.18276],"b__L_Forearm__":[-0.01906,0.30834,0.08722],"b__L_outShortSleeve_slot":[-0.0,0.15561,0.0],"b__L_ShoulderTwist__":[-0.0,-0.0,-0.0],"b__L_UpperArm__":[-0.02763,0.11994,0.06672],"b__L_Clavicle__":[0.0,0.06744,0.03865],"b__L_HandDangle_slot":[0.12531,-0.4586,0.03273],"b__L_shoulderbladeTarget_slot":[0.10649,0.02483,0.09077],"b__backNeck_slot":[-0.0,0.04374,0.0],"b__CAS_Glasses__":[0.0755,0.1092,0.0],"b__L_Eye__":[0.0,-0.0,-0.0],"b__L_LoLid__":[0.0,-0.0,-0.0],"b__L_UpLid__":[0.0,-0.0,-0.0],"b__CAS_L_EyeScale__":[0.0,0.00189,0.0],"b__L_InBrow__":[-0.015,0.0013,-0.03894],"b__L_MidBrow__":[-0.02192,-0.01363,-0.02141],"b__L_OutBrow__":[-0.01733,-0.02209,0.00182],"b__CAS_L_EyeArea__":[0.07552,0.07061,0.03541],"b__CAS_L_Nostril__":[0.00781,0.00823,0.01311],"b__CAS_NoseBridge__":[0.0356,0.0215,0.0],"b__CAS_NoseTip__":[-0.0,0.01656,-0.0],"b__CAS_R_Nostril__":[0.00781,0.00823,-0.01311],"b__CAS_NoseArea__":[0.023,0.10357,0.0],"b__R_Eye__":[-0.0,-0.0,0.0],"b__R_LoLid__":[-0.0,-0.0,0.0],"b__R_UpLid__":[-0.0,-0.0,0.0],"b__CAS_R_EyeScale__":[0.0,0.00189,-0.0],"b__R_InBrow__":[-0.015,0.0013,0.03895],"b__R_MidBrow__":[-0.02192,-0.01363,0.02141],"b__R_OutBrow__":[-0.01733,-0.02209,-0.00182],"b__CAS_R_EyeArea__":[0.07552,0.07061,-0.0354],"b__L_Mouth__":[-0.0,0.05277,-0.0],"b__L_UpLip__":[0.00546,0.05826,-0.01866],"b__mouth_slot":[-0.00535,0.05515,-0.03332],"b__R_Mouth__":[0.0,0.02455,-0.04672],"b__R_UpLip__":[0.00546,0.04361,-0.04289],"b__UpLip__":[0.00738,0.05597,-0.03382],"b__CAS_UpperMouthArea__":[-0.0,0.0383,-0.0],"b__CAS_Chin__":[-0.0,0.07057,0.0],"b__CAS_JawComp__":[-0.00687,0.04601,-0.0],"b__L_LoLip__":[-0.0,0.05548,0.0214],"b__LoLip__":[-0.00213,0.0603,0.01123],"b__R_LoLip__":[-0.0,0.05947,0],"b__CAS_LowerMouthArea__":[-0.02515,0.03138,-0.0],"b__Tounge__3":[0.0,0.01746,-0.0],"b__Tounge__2":[0.0,0.02603,0.0],"b__Tounge__1":[0.0,0.03806,0.0],"b__Jaw__":[0.03563,0.01569,0.0],"b__L_Cheek__":[0.02302,0.07997,0.03756],"b__L_Earring_slot":[0.0492,-0.00715,0.07874],"b__L_Squint__":[0.04177,0.09498,0.04001],"b__R_Cheek__":[0.02302,0.07997,-0.03756],"b__R_Earring_slot":[0.0492,-0.00715,-0.07874],"b__R_Squint__":[0.04177,0.09498,-0.04001],"b__Head__":[-0.07084,-0.02462,0.0],"b__Neck_slot":[0.03117,-0.06748,0.0],"b__Neck__":[-0.0079,0.15446,0.04113],"b__R_ArmExportPole__":[0.55297,0.10853,-0.35192],"b__R_chestTarget_slot":[-0.07524,0.02938,-0.04572],"b__R_ShoulderTarget_slot":[-0.0,0.12812,0.0],"b__R_Elbow__":[-0.0,-0.0,0.0],"b__R_ForearmTarget_slot":[-0.0,0.06092,-0.0],"b__R_Bracelet_slot":[0.0,0.12556,-0.0],"b__R_ForearmTwist__":[-0.00871,0.10861,-0.08987],"b__R_Index2__":[0.0,0.025,-0.0],"b__R_Index1__":[-0.0,0.044,0.0],"b__R_Index0__":[0.02015,0.06944,-0.03625],"b__R_Mid2__":[0.0,0.029,-0.0],"b__R_Mid1__":[-0.0,0.046,0.0],"b__R_Mid0__":[0.0236,0.05252,-0.05101],"b__R_Pinky2__":[0.0,0.022,-0.0],"b__R_Pinky1__":[-0.0,0.04,0.0],"b__R_Pinky0__":[0.02011,0.01653,-0.07093],"b__R_Ring2__":[0.0,0.027,0.0],"b__R_Ring1__":[-0.0245,0.0353,-0.00947],"b__R_Ring_slot":[0.0,0.01328,0.0],"b__R_Ring0__":[0.02341,0.03429,-0.06342],"b__R_Stigmata":[-0.00392,0.03358,-0.03087],"b__R_Thumb2__":[0.0,0.039,0.0],"b__R_Thumb1__":[-0.0,0.031,-0.0],"b__R_Thumb0__":[-0.0,0.03485,-0.0],"b__R_Hand__":[-0.01771,0.22087,-0.18276],"b__R_Forearm__":[-0.0188,0.30834,-0.08725],"b__R_outShortSleeve_slot":[0.0,0.15561,0.0],"b__R_ShoulderTwist__":[0.0,0.0,0.0],"b__R_UpperArm__":[-0.02763,0.11994,-0.06672],"b__R_Clavicle__":[0.0,0.07773,-0.0],"b__R_HandDangle_slot":[0.12529,-0.3815,-0.25654],"b__R_shoulderbladeTarget_slot":[0.10649,0.06668,-0.0664],"b__Spine2__":[-0.15315,0.03982,0.02033],"b__Spine1__":[-0.15992,0.02087,-0.01532],"b__Spine0__":[0,0.117,0],"b__ROOT_bind__":[0,1.0122,0],"b__ROOT__":[0,0,0]}};

  function qMulStore(a, ai, b, bi, out, oi) {
    var ax=a[ai], ay=a[ai+1], az=a[ai+2], aw=a[ai+3];
    var bx=b[bi], by=b[bi+1], bz=b[bi+2], bw=b[bi+3];
    out[oi]   = ax*bw + aw*bx + ay*bz - az*by;
    out[oi+1] = ay*bw + aw*by + az*bx - ax*bz;
    out[oi+2] = az*bw + aw*bz + ax*by - ay*bx;
    out[oi+3] = aw*bw - ax*bx - ay*by - az*bz;
  }
  function qInvCopy(a, ai, out, oi) {
    out[oi]=-a[ai]; out[oi+1]=-a[ai+1]; out[oi+2]=-a[ai+2]; out[oi+3]=a[ai+3];
  }
  function qRotVec(q, qi, vx, vy, vz, out, oi) {
    var qx=q[qi], qy=q[qi+1], qz=q[qi+2], qw=q[qi+3];
    var tx=2*(qy*vz - qz*vy), ty=2*(qz*vx - qx*vz), tz=2*(qx*vy - qy*vx);
    out[oi]   = vx + qw*tx + (qy*tz - qz*ty);
    out[oi+1] = vy + qw*ty + (qz*tx - qx*tz);
    out[oi+2] = vz + qw*tz + (qx*ty - qy*tx);
  }
  function qNormInto(x,y,z,w,out,oi) {
    var l=Math.sqrt(x*x+y*y+z*z+w*w)||1;
    out[oi]=x/l; out[oi+1]=y/l; out[oi+2]=z/l; out[oi+3]=w/l;
  }
  function Avatar3DClient(canvas, options) {
    this.canvas = canvas; this.options = options || {};
    this.active = false; this.segments = []; this.epoch = undefined;
    this.director = root.JannikDirector ? new root.JannikDirector() : { frame: function () { return { clip: 'stand', time: 0, mouth: [0, 0, 0] }; } };
    this.avatar = ''; this.outfit = ''; this.view = 'full';
    this.currentClip = ''; this.action = null; this.prevAction = null; this._lastDirectorAction = null;
    this.token = 0; this.anims = null; this.clipMap = {}; this.bones = {}; this.rest = {};
    this.lastT = 0; this.raf = 0; this.frames = 0; this.fpsSince = 0; this.fps = 0;
    this.privateOn = false; this.privatePromise = null; this.privateClips = [];
    this.modelCache = {}; this.modelCacheOrder = []; this.rawBaseMap = {}; this.restPos = {}; this._retarget = null; this._retargetClips = {}; this._retargetAvatar = '';
    this.sceneGroups = {}; this.sceneName = 'studio'; this.sceneEffect = ''; this.gymT = 0; this.bathT = 0; this.lastSceneError = '';
    this.living = false; this.livingOpts = {};
    this.basisContext = false;
    this.pointer = { x: 0, y: 0 }; this._blinkT = 0; this._blinkNext = 2.4; this._blinkAmt = 0; this._doubleBlink = false;
    this._qualityChecked = 0; this._pixelRatio = Math.min((typeof window !== 'undefined' && window.devicePixelRatio) || 1, 1.5);
    this.broken = false;
    this._loadingNow = false; this._retryCount = 0; this._retryAt = 0; this._animsRetryAt = 0;
    if (this._companionInit) this._companionInit();
    this._init();
  }
  Avatar3DClient.prototype._init = function () {
    var self = this;
    if (!root.THREE || !root.THREE.GLTFLoader) { this.broken = true; return; }
    try {
      var T = root.THREE;
      // Re-created clients reuse the same canvas element; reset its intrinsic size so repeated
      // avatar/private-mode switches do not multiply the drawing buffer every time.
      if (this.canvas) { this.canvas.width = 384; this.canvas.height = 576; }
      this.renderer = new T.WebGLRenderer({ canvas: this.canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
      this.renderer.setPixelRatio(this._pixelRatio);
      this.renderer.setClearColor(0x000000, 0);
      if (T.sRGBEncoding !== undefined) this.renderer.outputEncoding = T.sRGBEncoding;
      if (T.ACESFilmicToneMapping !== undefined) { this.renderer.toneMapping = T.ACESFilmicToneMapping; this.renderer.toneMappingExposure = 1.10; }
      // v74: iOS Safari can drop the WebGL context under memory pressure/backgrounding.
      // Keep the animation loop alive and restore rendering instead of freezing or
      // throwing every frame.
      if (this.canvas && this.canvas.addEventListener) {
        var cvEl = this.canvas;
        if (cvEl.__mateoGlHandlers) {
          try { cvEl.removeEventListener('webglcontextlost', cvEl.__mateoGlHandlers.lost, false); } catch (e) {}
          try { cvEl.removeEventListener('webglcontextrestored', cvEl.__mateoGlHandlers.restored, false); } catch (e) {}
        }
        var glHandlers = {
          lost: function (ev) { try { ev.preventDefault(); } catch (e) {} self._glLost = true; },
          restored: function () {
            self._glLost = false; self.lastT = 0; self._animsRetryAt = 0;
            try { if (self._rebuildClipMap && self.loadedAvatar) self._rebuildClipMap(); } catch (e) {}
            try { if (self._sync) self._sync(); } catch (e) {}
            try { if (self._frame) self._frame(); } catch (e) {}
          }
        };
        cvEl.__mateoGlHandlers = glHandlers;
        cvEl.addEventListener('webglcontextlost', glHandlers.lost, false);
        cvEl.addEventListener('webglcontextrestored', glHandlers.restored, false);
      }
    } catch (e) { this.broken = true; this._err(e); return; }
    var T = root.THREE;
    this.scene = new T.Scene();
    this.camera = new T.PerspectiveCamera(32, 0.75, 0.05, 30);
    this._syncCanvasSize(true);
    // Bright studio lighting: hemisphere + warm key + cool fill + rim + camera-follow fill.
    // The studio values are a safe minimum at every time of day and camera angle.
    this.ambient = new T.HemisphereLight(0xfff7ef, 0x4a5260, 0.98); this.scene.add(this.ambient);
    var key = new T.DirectionalLight(0xfff3e4, 1.32); key.position.set(-1.5, 2.8, 2.8); this.scene.add(key);
    var fill = new T.DirectionalLight(0xdbe9ff, 0.72); fill.position.set(1.9, 1.5, 2.2); this.scene.add(fill);
    var rim = new T.DirectionalLight(0xffffff, 0.56); rim.position.set(0.6, 2.1, -2.6); this.scene.add(rim);
    this.avatarFill = new T.PointLight(0xfff5ea, 0.36, 0, 0); this.scene.add(this.avatarFill);
    this.loader = new T.GLTFLoader();
    this._loadAnims();
    if (this._initPropSystem) this._initPropSystem();
    this._buildScenes();
    this._buildShower();
    this._buildRazor();
    this._buildCylinder();
    this._bindOrbit();
    if (!this._resizeBound && typeof window !== 'undefined' && window.addEventListener) {
      this._resizeBound = true;
      var selfResize = this;
      var onResize = function () { if (selfResize._syncCanvasSize(true) && selfResize._frame) selfResize._frame(); };
      window.addEventListener('resize', onResize, { passive: true });
      window.addEventListener('orientationchange', onResize, { passive: true });
      if (window.visualViewport && window.visualViewport.addEventListener) window.visualViewport.addEventListener('resize', onResize, { passive: true });
      if (typeof ResizeObserver !== 'undefined' && this.canvas) {
        try { new ResizeObserver(onResize).observe(this.canvas); } catch (e) {}
      }
    }
    this.fpsEl = (typeof document !== 'undefined') ? document.getElementById('avatarFps') : null;
    this.autoEvery = 30; this.autoNext = 0; this.autoOn = true;
    this.setScene('studio');
  };
  // The WebGL drawing buffer must follow the actual CSS viewport (and with it the
  // camera aspect ratio).  Previously the canvas stayed at its 384x576 fallback
  // forever, which letterboxed the scene and squeezed the avatar horizontally
  // whenever the camera was fitted for a different aspect.
  Avatar3DClient.prototype._syncCanvasSize = function (force) {
    if (!this.canvas || !this.renderer) return false;
    if (this.broken) return false;
    var c = this.canvas, cw = Number(c.clientWidth) || 0, ch = Number(c.clientHeight) || 0;
    if (cw < 2 || ch < 2) {
      var p = c.parentElement;
      if (p && p.getBoundingClientRect) {
        var pr0 = p.getBoundingClientRect();
        if (pr0.width > 2 && pr0.height > 2) { cw = pr0.width; ch = pr0.height; }
      }
    }
    if (cw < 2 || ch < 2) { cw = 384; ch = 576; }
    cw = Math.round(cw); ch = Math.round(ch);
    var dpr = (typeof window !== 'undefined' && Number(window.devicePixelRatio)) || 1;
    var maxPr = Math.min(dpr, 1.5);
    if (!(this._pixelRatio > 0)) this._pixelRatio = maxPr;
    if (this._pixelRatio > maxPr) this._pixelRatio = maxPr;
    var pr = Math.max(0.85, Math.min(maxPr, this._pixelRatio));
    var bw = Math.max(1, Math.floor(cw * pr)), bh = Math.max(1, Math.floor(ch * pr));
    var changed = !!(force || cw !== this._cssW || ch !== this._cssH || c.width !== bw || c.height !== bh);
    if (!changed) return false;
    this._cssW = cw; this._cssH = ch;
    this.renderer.setPixelRatio(pr);
    this.renderer.setSize(cw, ch, false);
    if (this.camera) {
      var aspect = Math.max(0.2, c.width / Math.max(1, c.height));
      if (Math.abs(this.camera.aspect - aspect) > 1e-4) {
        this.camera.aspect = aspect;
        this.camera.updateProjectionMatrix();
      }
    }
    return true;
  };
  Avatar3DClient.prototype._err = function (e) { if (this.options && this.options.error) this.options.error(e); };
  Avatar3DClient.prototype._loadAnims = function () {
    var self = this;
    if (this.anims) return Promise.resolve(this.anims);
    if (this.animPromise) return this.animPromise;
    var fetchParse = function (url) {
      return fetch(url, { cache: 'force-cache' }).then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.arrayBuffer();
      }).then(function (buf) {
        return new Promise(function (resolve, reject) {
          self.loader.parse(buf, '', function (gltf) { resolve(gltf); }, reject);
        });
      });
    };
    this.animPromise = fetchParse('/static/avatar3d/animations.glb').then(function (gltf) {
      self.anims = gltf.animations || [];
      self.rawBaseMap = {};
      self.anims.forEach(function (c) { self.rawBaseMap[c.name] = c; });
      // Packs load progressively in the background (library first so walking
      // and most interaction clips arrive before the large extra pack).
      self._packNames = ['animations_library.glb', 'animations_v70.glb', 'animations_extra.glb', 'animations_scenes.glb'];
      self._packsLoaded = {}; self._packsFailed = {}; self._packsPending = false;
      if (self.loadedAvatar) {
        self._rebuildClipMap();
        if (!self.currentClip) self._play('stand', 0, 0.016);
      }
      if (self._rebuildCompanionClips) self._rebuildCompanionClips();
      if (self._rebuildResidentActorClips) { try { self._rebuildResidentActorClips(); } catch (e) {} }
      // Do not hold the base animation promise or avatar loading hostage to
      // the large optional packs; _loop retries failed packs later.
      self._loadAnimsPacks().catch(function () {});
      return self.anims;
    }).catch(function (e) {
      self.animPromise = null;
      self._animsRetryAt = (typeof performance !== 'undefined' ? performance.now() : Date.now()) + 2500;
      self._err(e);
      return [];
    });
    return this.animPromise;
  };
  // Load the extra animation packs sequentially (memory-friendly on iPhone) with
  // retry on transient fetch/parse failures. A missing library pack previously
  // removed all walking clips silently and left the avatar sliding in stand pose.
  Avatar3DClient.prototype._loadAnimsPacks = function () {
    var self = this;
    if (!this._packNames || !this._packNames.length) return Promise.resolve();
    if (this._animsPacksPromise) return this._animsPacksPromise;
    var todo = this._packNames.filter(function (url) { return !(self._packsLoaded && self._packsLoaded[url]); });
    if (!todo.length) { this._packsPending = false; return Promise.resolve(); }
    this._packsPending = true;
    var loadOne = function (url, attempt) {
      return fetch('/static/avatar3d/' + url, { cache: 'force-cache' }).then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.arrayBuffer();
      }).then(function (raw) {
        return new Promise(function (resolve, reject) {
          self.loader.parse(raw, '', function (pkg) { resolve(pkg); }, reject);
        });
      }).then(function (pkg) {
        (pkg.animations || []).forEach(function (c) {
          self.rawBaseMap[c.name] = c;
          if (self.anims.indexOf(c) < 0) self.anims.push(c);
        });
        self._packsLoaded[url] = true;
        if (self._packsFailed) delete self._packsFailed[url];
        // Make each pack usable immediately after it arrives instead of waiting
        // for all remaining packs.
        if (self.loadedAvatar) {
          try { self._rebuildClipMap(); } catch (e) {}
        }
        if (self._rebuildCompanionClips) { try { self._rebuildCompanionClips(); } catch (e) {} }
        if (self._rebuildResidentActorClips) { try { self._rebuildResidentActorClips(); } catch (e) {} }
      }).catch(function () {
        if (attempt < 2) {
          return new Promise(function (res) { setTimeout(res, 450); }).then(function () { return loadOne(url, attempt + 1); });
        }
        self._packsFailed = self._packsFailed || {};
        self._packsFailed[url] = (typeof performance !== 'undefined' ? performance.now() : Date.now()) + 4500;
      });
    };
    var chain = Promise.resolve();
    todo.forEach(function (url) {
      chain = chain.then(function () {
        if (self._packsLoaded[url]) return null;
        return loadOne(url, 1);
      });
    });
    this._animsPacksPromise = chain.then(function () {
      self._animsPacksPromise = null;
      self._packsPending = false;
      if (self.loadedAvatar) self._rebuildClipMap();
      if (self._rebuildCompanionClips) self._rebuildCompanionClips();
      if (self._rebuildResidentActorClips) { try { self._rebuildResidentActorClips(); } catch (e) {} }
    });
    return this._animsPacksPromise;
  };
  Avatar3DClient.prototype._applyPrivateMap = function () {
    var self = this;
    if (!this.clipMap) this.clipMap = {};
    var wasPrivate = this.currentClip && this.currentClip.indexOf('private_') === 0;
    if (this.loadedAvatar) this._rebuildClipMap();
    if (this._rebuildCompanionClips) this._rebuildCompanionClips();
    if (this._rebuildResidentActorClips) { try { this._rebuildResidentActorClips(); } catch (e) {} }
    if (!this.privateOn && wasPrivate) {
      this.currentClip = '';
      if (this.action) { try { this.action.stop(); } catch (e) {} }
      this._play('stand', 0, 0.016);
    }
  };
  Avatar3DClient.prototype._loadPrivate = function () {
    var self = this;
    if (this.privateClips.length) return Promise.resolve(this.privateClips);
    if (this.privatePromise) return this.privatePromise;
    var headers = this.options.authHeaders ? this.options.authHeaders() : {};
    this.privatePromise = fetch('/api/avatar/3d/animations-private', { credentials: 'same-origin', headers: headers, cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.arrayBuffer();
    }).then(function (buf) {
      return new Promise(function (resolve, reject) {
        self.loader.parse(buf, '', function (gltf) {
          self.privateClips = gltf.animations || [];
          self._applyPrivateMap();
          resolve(self.privateClips);
        }, reject);
      });
    }).catch(function (e) { self.privatePromise = null; self._err(e); return []; });
    return this.privatePromise;
  };
  Avatar3DClient.prototype._prepareRetarget = function (avatar) {
    var sk = { avatar: avatar, names: [], nameToIdx: {}, parentIdx: [], order: [], identical: true };
    var bones = this.bones || {};
    var sourceRot = SRC_REST.rot, sourcePos = SRC_REST.pos;
    var name, bone;
    for (name in bones) {
      if (name.indexOf('b__') !== 0 || !sourceRot[name]) continue;
      sk.nameToIdx[name] = sk.names.length;
      sk.names.push(name);
    }
    var n = sk.names.length;
    var srcRest = new Float32Array(n * 4), tgtRest = new Float32Array(n * 4);
    var srcRestPos = new Float32Array(n * 3), tgtRestPos = new Float32Array(n * 3);
    for (var i = 0; i < n; i++) {
      name = sk.names[i];
      var sr = sourceRot[name], tr = this.rest[name];
      srcRest[i*4]=sr[0]; srcRest[i*4+1]=sr[1]; srcRest[i*4+2]=sr[2]; srcRest[i*4+3]=sr[3];
      if (tr) {
        tgtRest[i*4]=tr.x; tgtRest[i*4+1]=tr.y; tgtRest[i*4+2]=tr.z; tgtRest[i*4+3]=tr.w;
        if (Math.abs(sr[0]-tr.x)>1e-4 || Math.abs(sr[1]-tr.y)>1e-4 || Math.abs(sr[2]-tr.z)>1e-4 || Math.abs(sr[3]-tr.w)>1e-4) sk.identical = false;
      } else { tgtRest[i*4]=sr[0]; tgtRest[i*4+1]=sr[1]; tgtRest[i*4+2]=sr[2]; tgtRest[i*4+3]=sr[3]; sk.identical = false; }
      var sp = sourcePos[name] || [0,0,0], tp = this.restPos[name];
      srcRestPos[i*3]=sp[0]; srcRestPos[i*3+1]=sp[1]; srcRestPos[i*3+2]=sp[2];
      if (tp) {
        tgtRestPos[i*3]=tp.x; tgtRestPos[i*3+1]=tp.y; tgtRestPos[i*3+2]=tp.z;
        if (Math.abs(sp[0]-tp.x)>1e-4 || Math.abs(sp[1]-tp.y)>1e-4 || Math.abs(sp[2]-tp.z)>1e-4) sk.identical = false;
      } else { tgtRestPos[i*3]=sp[0]; tgtRestPos[i*3+1]=sp[1]; tgtRestPos[i*3+2]=sp[2]; sk.identical = false; }
    }
    // parent indices + topological order
    sk.parentIdx = new Int32Array(n);
    for (i = 0; i < n; i++) {
      bone = bones[sk.names[i]];
      var pname = bone && bone.parent && bone.parent.name;
      sk.parentIdx[i] = (pname && sk.nameToIdx[pname] !== undefined) ? sk.nameToIdx[pname] : -1;
    }
    var visited = new Uint8Array(n), order = [];
    function visit(idx) {
      if (visited[idx]) return;
      var pidx = sk.parentIdx[idx];
      if (pidx >= 0) visit(pidx);
      visited[idx] = 1; order.push(idx);
    }
    for (i = 0; i < n; i++) visit(i);
    sk.order = order;
    // world rest orientations (source + target) and inverses
    sk.srcW0 = new Float32Array(n * 4); sk.tgtW0 = new Float32Array(n * 4); sk.invSrcW0 = new Float32Array(n * 4);
    for (var oi = 0; oi < order.length; oi++) {
      i = order[oi]; var pi = sk.parentIdx[i];
      if (pi >= 0) {
        qMulStore(sk.srcW0, pi*4, srcRest, i*4, sk.srcW0, i*4);
        qMulStore(sk.tgtW0, pi*4, tgtRest, i*4, sk.tgtW0, i*4);
      } else {
        sk.srcW0[i*4]=srcRest[i*4]; sk.srcW0[i*4+1]=srcRest[i*4+1]; sk.srcW0[i*4+2]=srcRest[i*4+2]; sk.srcW0[i*4+3]=srcRest[i*4+3];
        sk.tgtW0[i*4]=tgtRest[i*4]; sk.tgtW0[i*4+1]=tgtRest[i*4+1]; sk.tgtW0[i*4+2]=tgtRest[i*4+2]; sk.tgtW0[i*4+3]=tgtRest[i*4+3];
      }
      qInvCopy(sk.srcW0, i*4, sk.invSrcW0, i*4);
    }
    sk.srcRest = srcRest; sk.tgtRest = tgtRest; sk.srcRestPos = srcRestPos; sk.tgtRestPos = tgtRestPos;
    this._retarget = sk;
    this._retargetAvatar = avatar;
    this._retargetClips = {};
  };
  Avatar3DClient.prototype._rebuildClipMap = function () {
    if (!this._retarget) { this.clipMap = {}; return; }
    var raw = {}, name;
    for (name in this.rawBaseMap) raw[name] = this.rawBaseMap[name];
    if (this.privateOn) this.privateClips.forEach(function (c) { raw[c.name] = c; });
    var map = {};
    for (name in raw) {
      var cached = this._retargetClips[name];
      if (!cached) {
        try {
          cached = this._retarget.identical ? raw[name] : this._retargetClip(raw[name]);
        } catch (e) {
          cached = raw[name];
        }
        cached = this._neutralizeRootClip(cached);
        cached = this._applyClipArmFixes(name, cached);
        cached = this._seatedTracks(name, cached, raw);
        this._retargetClips[name] = cached;
      }
      map[name] = cached;
    }
    this.clipMap = map;
  };
  // Keep every animation centered on the pedestal/mat: baked root motion must not
  // wander horizontally out of the scene or toward the camera. Vertical root motion
  // stays in the clip and is combined with the per-frame ground alignment below.
  Avatar3DClient.prototype._captureRootFrames = function () {
    var T = root.THREE;
    this._rootFrames = {};
    if (!this.bones || !this.root) return;
    this.root.updateMatrixWorld(true);
    for (var i = 0; i < 2; i++) {
      var name = i ? 'b__ROOT_bind__' : 'b__ROOT__';
      var bone = this.bones[name];
      if (!bone || !bone.parent) continue;
      var pq = new T.Quaternion(), pp = new T.Vector3();
      bone.parent.getWorldQuaternion(pq);
      bone.parent.getWorldPosition(pp);
      var rp = (this.restPos && this.restPos[name]) || bone.position;
      var w = new T.Vector3(rp.x, rp.y, rp.z).applyQuaternion(pq).add(pp);
      this._rootFrames[name] = {
        pq: pq, ipq: new T.Quaternion(-pq.x, -pq.y, -pq.z, pq.w), pp: pp, w: w
      };
    }
  };
  Avatar3DClient.prototype._neutralizeRootClip = function (clip) {
    if (!clip) return clip;
    var T = root.THREE, tracks = clip.tracks || [], outTracks = null;
    var v = new T.Vector3();
    for (var i = 0; i < tracks.length; i++) {
      var tr = tracks[i], name = tr.name || '';
      if (name !== 'b__ROOT_bind__.position' && name !== 'b__ROOT__.position') continue;
      var boneName = name.slice(0, -9);
      var fr = this._rootFrames ? this._rootFrames[boneName] : null;
      if (!fr || !tr.values) continue;
      var n = tr.times ? tr.times.length : 0;
      var vals = new Float32Array(tr.values), dirty = false;
      for (var k = 0; k < n; k++) {
        // Track values are local to the rotated root parent; lock the WORLD x/z
        // (horizontal floor plane) while keeping the animated world height.
        v.set(vals[k * 3], vals[k * 3 + 1], vals[k * 3 + 2]);
        v.applyQuaternion(fr.pq).add(fr.pp);
        var locked = (Math.abs(v.x - fr.w.x) > 1e-6 || Math.abs(v.z - fr.w.z) > 1e-6);
        if (locked) {
          dirty = true;
          v.x = fr.w.x; v.z = fr.w.z;
          v.sub(fr.pp).applyQuaternion(fr.ipq);
          vals[k * 3] = v.x; vals[k * 3 + 1] = v.y; vals[k * 3 + 2] = v.z;
        }
      }
      if (dirty) {
        if (!outTracks) outTracks = tracks.slice();
        outTracks[i] = new T.VectorKeyframeTrack(name, tr.times, vals);
      }
    }
    if (!outTracks) return clip;
    return new T.AnimationClip(clip.name, clip.duration, outTracks);
  };
  Avatar3DClient.prototype._retargetClip = function (rawClip) {
    var T = root.THREE, sk = this._retarget, n = sk.names.length;
    var rTracks = new Array(n), pTracks = new Array(n);
    for (var ti = 0; ti < rawClip.tracks.length; ti++) {
      var tr = rawClip.tracks[ti], tname = tr.name || '';
      if (tname.slice(-11) === '.quaternion') {
        var bidx = sk.nameToIdx[tname.slice(0, -11)];
        if (bidx !== undefined) rTracks[bidx] = tr;
      } else if (tname.slice(-9) === '.position') {
        var pidx = sk.nameToIdx[tname.slice(0, -9)];
        if (pidx !== undefined) pTracks[pidx] = tr;
      }
    }
    var master = null;
    for (var i = 0; i < n; i++) {
      var t1 = rTracks[i], t2 = pTracks[i];
      if (t1 && (!master || t1.times.length > master.length)) master = t1.times;
      if (t2 && (!master || t2.times.length > master.length)) master = t2.times;
    }
    if (!master || !master.length) return rawClip;
    var K = master.length, times = new Float32Array(K);
    for (var k = 0; k < K; k++) times[k] = master[k];
    var dur = rawClip.duration || (K > 1 ? times[K-1] : 1);
    var rConst = new Uint8Array(n), pConst = new Uint8Array(n);
    function isConst(tr, comps) {
      if (!tr) return true;
      var keys = tr.times.length; if (keys <= 1) return true;
      var v = tr.values;
      for (var kk = 1; kk < keys; kk++) for (var c = 0; c < comps; c++) if (Math.abs(v[kk*comps+c] - v[c]) > 2e-4) return false;
      return true;
    }
    for (i = 0; i < n; i++) { if (rTracks[i]) rConst[i] = isConst(rTracks[i], 4) ? 1 : 0; if (pTracks[i]) pConst[i] = isConst(pTracks[i], 3) ? 1 : 0; }
    var rCur = new Int32Array(n), pCur = new Int32Array(n);
    var sq = new Float32Array(n*4), sp = new Float32Array(n*3), sw = new Float32Array(n*4), tw = new Float32Array(n*4);
    var tqOut = new Float32Array(n * K * 4), tpOut = new Float32Array(n * K * 3);
    var tmpQ = new Float32Array(4), tmpQ2 = new Float32Array(4), tmpV = new Float32Array(3), tmpV2 = new Float32Array(3);
    function sampleQuat(idx, t, out, off) {
      var tr = rTracks[idx];
      if (!tr) { out[off]=sk.srcRest[idx*4]; out[off+1]=sk.srcRest[idx*4+1]; out[off+2]=sk.srcRest[idx*4+2]; out[off+3]=sk.srcRest[idx*4+3]; return; }
      var vals = tr.values, nk = tr.times.length;
      if (rConst[idx] || nk <= 1) { out[off]=vals[0]; out[off+1]=vals[1]; out[off+2]=vals[2]; out[off+3]=vals[3]; return; }
      var tt = tr.times, ci = rCur[idx];
      if (ci > nk-2) ci = nk-2;
      while (ci < nk-2 && t > tt[ci+1] + 1e-6) ci++;
      while (ci > 0 && t < tt[ci] - 1e-6) ci--;
      rCur[idx] = ci;
      if (t <= tt[0] + 1e-6) { out[off]=vals[0]; out[off+1]=vals[1]; out[off+2]=vals[2]; out[off+3]=vals[3]; return; }
      if (t >= tt[nk-1] - 1e-6) { var e=(nk-1)*4; out[off]=vals[e]; out[off+1]=vals[e+1]; out[off+2]=vals[e+2]; out[off+3]=vals[e+3]; return; }
      var t0=tt[ci], t1=tt[ci+1], a=(t-t0)/Math.max(1e-9,t1-t0), b=1-a;
      qNormInto(vals[ci*4]*b+vals[(ci+1)*4]*a, vals[ci*4+1]*b+vals[(ci+1)*4+1]*a, vals[ci*4+2]*b+vals[(ci+1)*4+2]*a, vals[ci*4+3]*b+vals[(ci+1)*4+3]*a, out, off);
    }
    function samplePos(idx, t, out, off) {
      var tr = pTracks[idx];
      if (!tr) { out[off]=sk.srcRestPos[idx*3]; out[off+1]=sk.srcRestPos[idx*3+1]; out[off+2]=sk.srcRestPos[idx*3+2]; return; }
      var vals = tr.values, nk = tr.times.length;
      if (pConst[idx] || nk <= 1) { out[off]=vals[0]; out[off+1]=vals[1]; out[off+2]=vals[2]; return; }
      var tt = tr.times, ci = pCur[idx];
      if (ci > nk-2) ci = nk-2;
      while (ci < nk-2 && t > tt[ci+1] + 1e-6) ci++;
      while (ci > 0 && t < tt[ci] - 1e-6) ci--;
      pCur[idx] = ci;
      if (t <= tt[0] + 1e-6) { out[off]=vals[0]; out[off+1]=vals[1]; out[off+2]=vals[2]; return; }
      if (t >= tt[nk-1] - 1e-6) { var e=(nk-1)*3; out[off]=vals[e]; out[off+1]=vals[e+1]; out[off+2]=vals[e+2]; return; }
      var t0=tt[ci], t1=tt[ci+1], a=(t-t0)/Math.max(1e-9,t1-t0), b=1-a;
      out[off]=vals[ci*3]*b+vals[(ci+1)*3]*a; out[off+1]=vals[ci*3+1]*b+vals[(ci+1)*3+1]*a; out[off+2]=vals[ci*3+2]*b+vals[(ci+1)*3+2]*a;
    }
    for (k = 0; k < K; k++) {
      var t = times[k];
      for (i = 0; i < n; i++) { sampleQuat(i, t, sq, i*4); if (pTracks[i]) samplePos(i, t, sp, i*3); }
      for (var oi = 0; oi < sk.order.length; oi++) {
        i = sk.order[oi]; var pi = sk.parentIdx[i];
        if (pi >= 0) qMulStore(sw, pi*4, sq, i*4, sw, i*4); else { sw[i*4]=sq[i*4]; sw[i*4+1]=sq[i*4+1]; sw[i*4+2]=sq[i*4+2]; sw[i*4+3]=sq[i*4+3]; }
        qMulStore(sw, i*4, sk.invSrcW0, i*4, tmpQ, 0);
        qMulStore(tmpQ, 0, sk.tgtW0, i*4, tw, i*4);
        if (pi >= 0) { qInvCopy(tw, pi*4, tmpQ2, 0); qMulStore(tmpQ2, 0, tw, i*4, tqOut, (i*K + k)*4); }
        else { tqOut[(i*K+k)*4]=tw[i*4]; tqOut[(i*K+k)*4+1]=tw[i*4+1]; tqOut[(i*K+k)*4+2]=tw[i*4+2]; tqOut[(i*K+k)*4+3]=tw[i*4+3]; }
        if (pTracks[i]) {
          var dx = sp[i*3] - sk.srcRestPos[i*3], dy = sp[i*3+1] - sk.srcRestPos[i*3+1], dz = sp[i*3+2] - sk.srcRestPos[i*3+2];
          if (pi >= 0) {
            qRotVec(sw, pi*4, dx, dy, dz, tmpV, 0);
            qInvCopy(tw, pi*4, tmpQ2, 0);
            qRotVec(tmpQ2, 0, tmpV[0], tmpV[1], tmpV[2], tmpV2, 0);
          } else { tmpV2[0]=dx; tmpV2[1]=dy; tmpV2[2]=dz; }
          tpOut[(i*K+k)*3] = sk.tgtRestPos[i*3] + tmpV2[0];
          tpOut[(i*K+k)*3+1] = sk.tgtRestPos[i*3+1] + tmpV2[1];
          tpOut[(i*K+k)*3+2] = sk.tgtRestPos[i*3+2] + tmpV2[2];
        }
      }
    }
    var outTracks = [];
    var eqTime = new Float32Array([0, Math.max(dur, 1/30)]);
    for (i = 0; i < n; i++) {
      var bname = sk.names[i];
      if (rTracks[i]) {
        if (rConst[i]) {
          var qv = new Float32Array(8); var off0 = i*K*4;
          qv[0]=tqOut[off0]; qv[1]=tqOut[off0+1]; qv[2]=tqOut[off0+2]; qv[3]=tqOut[off0+3];
          qv[4]=qv[0]; qv[5]=qv[1]; qv[6]=qv[2]; qv[7]=qv[3];
          outTracks.push(new T.QuaternionKeyframeTrack(bname + '.quaternion', eqTime, qv));
        } else {
          var rv = new Float32Array(K*4);
          for (k = 0; k < K; k++) { var so=(i*K+k)*4; rv[k*4]=tqOut[so]; rv[k*4+1]=tqOut[so+1]; rv[k*4+2]=tqOut[so+2]; rv[k*4+3]=tqOut[so+3]; }
          outTracks.push(new T.QuaternionKeyframeTrack(bname + '.quaternion', times, rv));
        }
      }
      if (pTracks[i]) {
        if (pConst[i]) {
          var pv = new Float32Array(6); var po0 = i*K*3;
          var x0=tpOut[po0], y0=tpOut[po0+1], z0=tpOut[po0+2];
          if (Math.abs(x0-sk.tgtRestPos[i*3])<2e-4 && Math.abs(y0-sk.tgtRestPos[i*3+1])<2e-4 && Math.abs(z0-sk.tgtRestPos[i*3+2])<2e-4) continue;
          pv[0]=x0; pv[1]=y0; pv[2]=z0; pv[3]=x0; pv[4]=y0; pv[5]=z0;
          outTracks.push(new T.VectorKeyframeTrack(bname + '.position', eqTime, pv));
        } else {
          var pv2 = new Float32Array(K*3);
          for (k = 0; k < K; k++) { var so2=(i*K+k)*3; pv2[k*3]=tpOut[so2]; pv2[k*3+1]=tpOut[so2+1]; pv2[k*3+2]=tpOut[so2+2]; }
          outTracks.push(new T.VectorKeyframeTrack(bname + '.position', times, pv2));
        }
      }
    }
    return new T.AnimationClip(rawClip.name, dur, outTracks);
  };
  Avatar3DClient.prototype.timeline = function (timeline, start, duration) {
    this.segments.push({ timeline: timeline, start: start, duration: duration });
    if (this.segments.length > 64) this.segments.shift();
  };
  Avatar3DClient.prototype.clear = function () { this.segments = []; };
  Avatar3DClient.prototype.setView = function (v) { this.view = v === 'portrait' ? 'portrait' : 'full'; this._frame(); };
  Avatar3DClient.prototype.setActive = function (active) {
    this.active = !!active;
    if (this.active) { if (!this.raf) this._loop(); }
    else { cancelAnimationFrame(this.raf); this.raf = 0; }
    this._sync();
  };
  Avatar3DClient.prototype._inBathroomContext = function (pose) {
    // In bathroom/shower/sauna scenes every avatar uses only its original base model.
    var effect = this.sceneEffect || '';
    var pRoom = String((pose && (pose.room || pose.scene)) || '');
    return !!(pose && (pose.bathroom || pose.shower || pose.context === 'bathroom' || pose.context === 'sauna'
      || pRoom === 'bathroom' || pRoom === 'sauna'))
      || this.sceneName === 'bathroom' || this.sceneName === 'sauna' || !!this.showerOn
      || ['bath', 'shave', 'care', 'run', 'hair', 'soap', 'rinse', 'brush', 'sauna', 'aufguss'].indexOf(effect) >= 0;
  };
  Avatar3DClient.prototype._actorModelContext = function (pose, basisContext) {
    var pRoom = String((pose && (pose.room || pose.scene)) || '');
    var ctx = String((pose && pose.context) || '');
    if (ctx) return ctx;
    if (pRoom === 'sauna' || this.sceneName === 'sauna') return 'sauna';
    if (basisContext) return 'bathroom';
    if (pRoom === 'bathroom') return 'bathroom';
    return '';
  };
  Avatar3DClient.prototype._sync = function () {
    if (this.broken || !this.active || !this.options.getPose) return;
    var p = this.options.getPose();
    var avatar = p.avatar, view = p.view || 'full';
    var basisContext = this._inBathroomContext(p);
    this.basisContext = basisContext;
    this._modelContext = this._actorModelContext(p, basisContext);
    var outfit = basisContext ? 'basis' : p.outfit;
    if (!!p.private !== this.privateOn) {
      this.privateOn = !!p.private;
      if (this.privateOn) this._loadPrivate();
      else {
        this._applyPrivateMap(); this._trimCache();
        if ((this.outfit === 'nude' || this.outfit === 'basis' || this.loadedOutfit === 'nude' || this.loadedOutfit === 'basis') && outfit !== 'nude' && outfit !== 'basis') {
          // Never leave a protected model visible after private mode is turned off.
          if (this.root) { this._disposeRoot(this.root); this.root = null; }
          this.loadedAvatar = ''; this.loadedOutfit = '';
        }
      }
    }
    if (this._syncCompanion) this._syncCompanion();
    if (view !== this.view) this.setView(view);
    if (!/^[a-z_]+$/.test(avatar || '') || !/^(alltag|sport|nude|privat|basis)$/.test(outfit || '')) return;
    if ((outfit === 'nude' || outfit === 'basis') && !this.privateOn
        && !(outfit === 'basis' && basisContext)) return;
    if (avatar === this.avatar && outfit === this.outfit) {
      if ((this.loadedAvatar !== avatar || this.loadedOutfit !== outfit) && !this._loadingNow) {
        var now = (typeof performance !== 'undefined' ? performance.now() : Date.now());
        if (!this._retryAt || now >= this._retryAt) {
          this._loadModel(avatar, outfit, this.loadedAvatar === avatar && avatar !== '');
        }
      }
      return;
    }
    var sameAvatar = avatar === this.avatar && this.avatar !== '';
    this.avatar = avatar; this.outfit = outfit;
    this._loadModel(avatar, outfit, sameAvatar);
  };
  Avatar3DClient.prototype._modelCacheLimit = function () {
    if (this._cacheLimit == null) {
      var ua = (typeof navigator !== 'undefined' && navigator.userAgent) ? String(navigator.userAgent) : '';
      var mem = (typeof navigator !== 'undefined' && Number(navigator.deviceMemory)) || 0;
      // iPhone 13 has 4 GB RAM: 12 GLB buffers (~110-140 MB raw plus decoded
      // geometry/GPU textures) are unnecessary for two avatars. Keep a mobile
      // LRU of 4 (two avatars × two everyday outfits); desktop keeps 12.
      var lowMem = /iPhone|iPod/i.test(ua) || (mem > 0 && mem <= 4);
      this._cacheLimit = lowMem ? 4 : 12;
    }
    return this._cacheLimit;
  };
  // Preloads and both actors can request the same GLB before its first download ends.
  Avatar3DClient.prototype._modelBytes = function (url, headers) {
    var self = this, pending = this._pendingModels || (this._pendingModels = new Map());
    var cached = this.modelCache[url];
    if (cached) {
      this._cacheBuffer(url, cached);
      return Promise.resolve(cached);
    }
    if (pending.has(url)) return pending.get(url);
    // Public everyday outfits may live in the browser's private HTTP cache
    // (versioned model URL). Nude/Basis stay strictly no-store.
    var outfitForCache = urlOutfit(url);
    var cacheMode = (outfitForCache === 'nude' || outfitForCache === 'basis') ? 'no-store' : 'default';
    var request = fetch(url, { credentials: 'same-origin', headers: headers, cache: cacheMode })
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.arrayBuffer();
      }).then(function (buf) {
        self._cacheBuffer(url, buf);
        return buf;
      }).finally(function () { pending.delete(url); });
    pending.set(url, request);
    return request;
  };
  Avatar3DClient.prototype._cacheBuffer = function (url, buf) {
    // A preload can finish after private mode was closed.
    var outfit = urlOutfit(url);
    if (!this.privateOn && (outfit === 'nude' || outfit === 'basis')) return;
    this.modelCache[url] = buf;
    var index = this.modelCacheOrder.indexOf(url);
    if (index >= 0) this.modelCacheOrder.splice(index, 1);
    this.modelCacheOrder.push(url);
    // Keep a small LRU large enough for both avatars without unbounded growth;
    // the limit is device-dependent (see _modelCacheLimit).
    var limit = this._modelCacheLimit();
    while (this.modelCacheOrder.length > limit) {
      var old = this.modelCacheOrder.shift();
      if (old && old !== url) delete this.modelCache[old];
    }
  };
  Avatar3DClient.prototype._trimCache = function () {
    var keep = {};
    this.modelCacheOrder.forEach(function (u) { var o = urlOutfit(u); if ((o !== 'nude' && o !== 'basis') || this.privateOn) keep[u] = true; }, this);
    Object.keys(this.modelCache).forEach(function (u) {
      var uo = urlOutfit(u);
      if ((uo === 'nude' || uo === 'basis') && !this.privateOn) {
        delete this.modelCache[u];
        var i = this.modelCacheOrder.indexOf(u);
        if (i >= 0) this.modelCacheOrder.splice(i, 1);
      }
    }, this);
  };
  Avatar3DClient.prototype._notifyLoading = function (loading, avatar) {
    if (this.options && this.options.loading) {
      try { this.options.loading(!!loading, avatar || this.avatar); } catch (e) {}
    }
  };
  Avatar3DClient.prototype._loadModel = function (avatar, outfit, sameAvatar) {
    var self = this, token = ++this.token;
    var file = (outfit === 'privat' || outfit === 'nude') ? 'nude' : outfit;
    var url = avatarModelUrl(avatar, file, this._modelContext || '');
    var headers = this.options.authHeaders ? this.options.authHeaders() : {};
    this._loadingNow = true;
    this._notifyLoading(true, avatar);
    // Start/continue animation loading in parallel, but never block the avatar
    // on the large animation packs: show the selected model as soon as its
    // GLB is parsed, then attach motion as clips become available.
    this._loadAnims();
    var got = this._modelBytes(url, headers);
    got.then(function (buf) {
      if (token !== self.token) return null;
      return new Promise(function (resolve, reject) {
        self.loader.parse(buf, '', function (gltf) { resolve(gltf); }, reject);
      });
    }).then(function (gltf) {
      if (!gltf || token !== self.token) return null;
      self._loadingNow = false;
      self._retryCount = 0; self._retryAt = 0;
      self._install(gltf, avatar, outfit, sameAvatar);
      if (self.anims && !self.currentClip) {
        try {
          self._rebuildClipMap();
          self._play('stand', 0, 0.016);
        } catch (e) {}
      }
      self._notifyLoading(false, avatar);
      self._preloadOutfits(avatar);
    }).catch(function (e) {
      if (token !== self.token) return;
      self._loadingNow = false;
      self._retryCount++;
      var now = (typeof performance !== 'undefined' ? performance.now() : Date.now());
      self._retryAt = now + Math.min(5000, 700 * Math.pow(1.8, Math.min(5, self._retryCount)));
      self._err(e);
      // Keep the selected avatar and its loading hint; the next _sync retries.
      self._notifyLoading(true, avatar);
    });
  };
  Avatar3DClient.prototype._preloadOutfits = function (avatar) {
    var self = this;
    if (this.basisContext || this._modelCacheLimit() <= 4) return;
    var list = ['sport'];
    if (this.privateOn) { list.push('nude'); list.push('basis'); }
    var headers = this.options.authHeaders ? this.options.authHeaders() : {};
    var schedule = function () {
      if (self.avatar !== avatar || self._loadingNow) return;
      list.forEach(function (o) {
        var url = avatarModelUrl(avatar, o);
        if (self.modelCache[url]) return;
        self._modelBytes(url, headers).catch(function () {});
      });
    };
    // Only preload after the background animation packs finished (plus a short
    // pause), so avatar selection and base motion are never starved on slow links.
    var wait = this._animsPacksPromise || Promise.resolve();
    if (!this._animsPacksPromise && this.animPromise) {
      wait = this.animPromise.then(function () { return self._animsPacksPromise || Promise.resolve(); });
    }
    wait.then(function () { setTimeout(schedule, 2200); });
  };
  Avatar3DClient.prototype._disposeRoot = function (obj) {
    if (!obj) return;
    this.scene.remove(obj);
    obj.traverse(function (o) {
      if (o.geometry && o.geometry.dispose) { try { o.geometry.dispose(); } catch (e) {} }
      var mats = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
      mats.forEach(function (m) {
        if (!m) return;
        Object.keys(m).forEach(function (k) {
          var v = m[k];
          if (v && v.isTexture && v.dispose) { try { v.dispose(); } catch (e) {} }
        });
        if (m.dispose) { try { m.dispose(); } catch (e) {} }
      });
    });
  };
  Avatar3DClient.prototype._groundY = function () {
    if (this._groundYOverride != null) return this._groundYOverride;
    if (this.virtualCylinder) return 0.0245;
    if (this.showerOn) return 0.07;
    switch (this.sceneName) {
      case 'studio': return 0.02;
      case 'living': case 'sofa': case 'bedroom': return 0.0055;
      case 'bathroom': return 0.0155;
      case 'kitchen': case 'study': case 'sauna': return 0.0155;
      case 'fitness': return 0.021;
      default: return 0.0005;
    }
  };
  Avatar3DClient.prototype._prepareGround = function () {
    var mesh = null, best = -1;
    this.root.traverse(function (o) {
      if (!o.isSkinnedMesh || !o.geometry || !o.geometry.attributes || !o.geometry.attributes.skinIndex) return;
      var mat = Array.isArray(o.material) ? o.material[0] : o.material;
      var count = o.geometry.attributes.position ? o.geometry.attributes.position.count : 0;
      var score = (mat && mat.map ? 1e7 : 0) + count;
      if (score > best) { best = score; mesh = o; }
    });
    this.bodyMesh = mesh;
    this.groundIndices = null;
    this.buttIndices = []; this.thighIndices = []; this.torsoIndices = []; this.backIndices = [];
    this.lowerIndices = []; this.seatIndices = [];
    if (!mesh) return;
    var pos = mesh.geometry.attributes.position, n = pos.count;
    var stride = Math.max(1, Math.floor(n / 850));
    var used = new Uint8Array(n), idx = [];
    for (var i = 0; i < n; i += stride) { if (!used[i]) { used[i] = 1; idx.push(i); } }
    // Full-resolution feet/lower legs plus a spread sample of the whole body so
    // lying, kneeling and inverted poses rest on whichever part actually touches.
    for (var j = 0; j < n; j++) {
      if (pos.getY(j) < 0.24 && !used[j]) { used[j] = 1; idx.push(j); }
    }
    this.groundIndices = idx;
    // Anatomical contact sets: buttocks (dominant Pelvis, below waist), upper
    // thighs, torso/back (posterior side) and lower legs/feet.  Using dominant
    // skin weights prevents hands/arms from being mistaken for the seat contact.
    var si = mesh.geometry.attributes.skinIndex, sw = mesh.geometry.attributes.skinWeight;
    var bones = mesh.skeleton && mesh.skeleton.bones ? mesh.skeleton.bones : [];
    var butt = [], thigh = [], torso = [], back = [], lower = [];
    for (var k = 0; k < n; k++) {
      var sy = pos.getY(k), sx = Math.abs(pos.getX(k)), sz = pos.getZ(k);
      if (sy < 0.55 && (k % 2 === 0 || sy < 0.24)) lower.push(k);
      if (si && sw && bones.length) {
        var bw = 0, bj = -1;
        for (var w = 0; w < 4; w++) {
          var wv = sw.getComponent ? sw.getComponent(k, w) : sw.array[k * 4 + w];
          if (wv > bw) { bw = wv; bj = si.getComponent ? si.getComponent(k, w) : si.array[k * 4 + w]; }
        }
        var bn = (bones[bj] && bones[bj].name) || '';
        var crotch = sx < 0.085 && sz > 0.055 && sy < 0.86;
        if (/Pelvis/.test(bn) && sy >= 0.76 && sy <= 1.08 && !crotch) butt.push(k);
        if (/Thigh/.test(bn) && sy >= 0.50 && sy <= 0.80 && !crotch) thigh.push(k);
        if (/(Spine|Chest|Neck|Pelvis)/.test(bn) && sy >= 0.78 && sy <= 1.58 && sx <= 0.22 && k % 2 === 0) {
          torso.push(k);
          if (sz <= 0.05) back.push(k);
        }
      } else {
        if (sy >= 0.76 && sy <= 1.08 && k % 2 === 0) butt.push(k);
        if (sy >= 0.78 && sy <= 1.58 && sx <= 0.22 && k % 2 === 0) torso.push(k);
      }
    }
    this.buttIndices = butt.length ? butt : idx;
    this.thighIndices = thigh;
    this.torsoIndices = torso.length ? torso : idx;
    this.backIndices = back.length ? back : this.torsoIndices;
    this.lowerIndices = lower.length ? lower : idx;
    this.seatIndices = this.buttIndices.concat(this.thighIndices);
    this._groundVec = new root.THREE.Vector3();
  };
  Avatar3DClient.prototype._requiredCameraDist = function (bounds, marginX, marginY) {
    var T = root.THREE, cam = this.camera;
    if (!cam) return 3.4;
    var cy = this._camBaseY != null ? this._camBaseY : 0.96;
    var floor = this._groundY();
    var pad = 0.05;
    var fx = Number(this._viewFocusX) || 0, fz = Number(this._viewFocusZ) || 0;
    var xMin = bounds.minX - pad, xMax = bounds.maxX + pad;
    var yMin = floor - 0.015, yMax = Math.max(bounds.maxY + 0.07, this.showerOn ? 2.25 : 0);
    var zMin = bounds.minZ - pad, zMax = bounds.maxZ + pad;
    var v = this._camVec || (this._camVec = new T.Vector3());
    var dist = 2.2;
    for (var iter = 0; iter < 4; iter++) {
      cam.fov = 32;
      var lift = Number(this._viewCamLift) || 0;
      var reqYaw = Number(this._viewCamYaw) || 0;
      var reqElev = Number(this._viewCamElev) || 0;
      if (reqElev > 0.001) {
        var fyElev = this._viewFocusY != null ? Number(this._viewFocusY) : (floor + 0.62);
        var hd = Math.cos(reqElev) * dist;
        cam.position.set(fx + Math.sin(reqYaw) * hd, fyElev + Math.sin(reqElev) * dist, fz + Math.cos(reqYaw) * hd);
        cam.lookAt(fx, fyElev, fz);
      } else {
        cam.position.set(fx + Math.sin(reqYaw) * dist, cy + 0.06 + lift, fz + Math.cos(reqYaw) * dist);
        cam.lookAt(fx, cy + lift * 0.25, fz);
      }
      cam.updateMatrixWorld(true);
      cam.updateProjectionMatrix();
      var worst = 0;
      for (var xi = 0; xi < 2; xi++) for (var yi = 0; yi < 2; yi++) for (var zi = 0; zi < 2; zi++) {
        v.set(xi ? xMax : xMin, yi ? yMax : yMin, zi ? zMax : zMin).project(cam);
        var req = Math.max(Math.abs(v.x) / marginX, Math.abs(v.y) / marginY);
        if (req > worst) worst = req;
      }
      if (worst <= 1.0005) break;
      dist *= worst * 1.005;
    }
    // Bounding-box corners are conservative for a human silhouette; this factor
    // fills ~80% of the portrait canvas while keeping the measured body in frame.
    return dist * 0.84;
  };
  Avatar3DClient.prototype._fitCamera = function (bounds) {
    if (!this.camera || !bounds || this.view === 'portrait' || this.virtualCylinder) return;
    var floor = this._groundY();
    var minDist = this._camMinDist || 3.4;
    var targetDist = Math.max(minDist, this._requiredCameraDist(bounds, 0.90, 0.88));
    var cur = this._camDist || minDist;
    // Zoom out immediately so limbs/feet never leave the frame, ease back in gently.
    this._camDist = targetDist >= cur ? targetDist : cur + (targetDist - cur) * 0.10;
    var cy = this._camBaseY != null ? this._camBaseY : 0.96;
    var fx = Number(this._viewFocusX) || 0, fz = Number(this._viewFocusZ) || 0;
    var lift = Number(this._viewCamLift) || 0;
    var cyaw = Number(this._viewCamYaw) || 0;
    var cele = Number(this._viewCamElev) || 0;
    this.camera.fov = 32;
    if (cele > 0.001) {
      var fyE = this._viewFocusY != null ? Number(this._viewFocusY) : (floor + 0.62);
      var hdE = Math.cos(cele) * this._camDist;
      this.camera.position.set(fx + Math.sin(cyaw) * hdE, fyE + Math.sin(cele) * this._camDist,
        fz + Math.cos(cyaw) * hdE);
      this.camera.lookAt(fx, fyE, fz);
    } else {
      this.camera.position.set(fx + Math.sin(cyaw) * this._camDist, cy + 0.06 + lift,
        fz + Math.cos(cyaw) * this._camDist);
      this.camera.lookAt(fx, cy + lift * 0.25, fz);
    }
    this.camera.updateMatrixWorld(true);
  };
  // Same shoulder-to-wrist reach as the Blender LOC_DIFF driver. Use
  // world distances so retargeted clips and both rest orientations work.
  Avatar3DClient.prototype._updateArmFlex = function () {
    if (!this.armTargets || !this.armTargets.length) return;
    var a = this._armA, b = this._armB, c = this._armC;
    for (var i = 0; i < this.armTargets.length; i++) {
      var t = this.armTargets[i];
      a.setFromMatrixPosition(t.shoulder.matrixWorld);
      b.setFromMatrixPosition(t.elbow.matrixWorld);
      c.setFromMatrixPosition(t.wrist.matrixWorld);
      var length = a.distanceTo(b) + b.distanceTo(c);
      if (length > 1e-6) {
        var reach = a.distanceTo(c) / length;
        t.values[t.index] = Math.min(1, Math.max(0, (0.986 - reach) / 0.395));
      }
    }
  };
  var SOFA_LIE = new Set([
    'ls_rejection_01', 'ls_rejection_02', 'ls_rejection_06', 'ls_rejection_07', 'ls_rejection_08',
    'ls_rejection_10', 'ls_rejection_13'
  ]);
  // Per-clip seating parameters (metres / radians): no blanket offset.  z is the
  // pelvis target depth on the sofa; yaw orients clips authored sideways/crossed.
  var SEAT_TUNING = {
    'crossleg': {z: -1.12},
    'rascgal_sit_03': {z: -1.06}, 'rascgal_sit_04': {z: -1.04}, 'rascgal_sit_05': {z: -1.06},
    'rascgal_sit_07': {z: -1.04}, 'rascgal_sit_08': {z: -1.04}, 'rascgal_sit_09': {z: -1.04},
    'rascgal_sit_10': {z: -1.12}, 'rascgal_sit_11': {z: -1.12}, 'rascgal_sit_12': {z: -1.12},
    'rascgal_sit_13': {z: -1.12}, 'rascgal_sit_14': {z: -1.12}, 'rascgal_sit_18': {z: -1.12},
    'a2sit_bankgespraech_01': {z: -1.12}, 'a2sit_sofaruhe_01': {z: -1.12},
    'a2sit_sofaunterhaltung_01': {z: -1.10}, 'a2sit_sofagespraech_01': {z: -1.08},
    'a2sit_sofagespraech_03': {z: -1.08},
    'a2sit_sitzdialog_01': {z: -1.04}, 'a2sit_sitzdialog_02': {z: -1.04},
    'a2sit_sitzdialog_03': {z: -1.02}, 'a2sit_sitzdialog_04': {z: -1.02},
    'a2sit_sitzgespraech_01': {z: -1.02}, 'a2sit_sitzgespraech_02': {z: -1.02},
    'a2sit_sitzgespraech_03': {z: -1.02}, 'a2sit_sitzgespraech_04': {z: -1.02},
    'a2sit_sofaplausch_01': {z: -1.08}, 'a2sit_sofaplausch_02': {z: -1.08},
    'a2sit_sofaplausch_03': {z: -1.08}, 'a2sit_sofaplausch_04': {z: -1.08},
    'a2sit_sofaunterhaltung_02': {z: -1.05}, 'a2sit_trost_01': {z: -1.06},
    'a2sit_trost_02': {z: -1.06}, 'a2sit_trost_03': {z: -1.06},
    'a2sit_traurige_unterstuetzung_01': {z: -1.06},
    'a2sit_traurige_unterstuetzung_02': {z: -1.06},
    'a2sit_sitznickerchen_01': {z: -1.05}, 'a2sit_sofaruhe_02': {z: -1.05},
    // v57: clips authored facing the backrest (feet behind pelvis) are turned to the front edge.
    'ls_rejection_03': {z: -1.00, yaw: Math.PI}, 'ls_rejection_04': {z: -1.00, yaw: Math.PI},
    'ls_rejection_05': {z: -1.00, yaw: Math.PI}, 'ls_rejection_11': {z: -1.00, yaw: Math.PI},
    'ls_rejection_12': {z: -1.00, yaw: Math.PI},
    'ls_sit_chair_03': {z: -1.00, yaw: Math.PI}, 'ls_sit_chair_05': {z: -1.00, yaw: Math.PI}
  };
  // v59: clips authored sideways are rotated so their pelvis/torso faces the
  // room (+z); values derive from the neutral skeleton facing direction.
  var SEAT_YAW = {
    'a2sit_bankgespraech_01': -1.23,
    'a2sit_sitzgespraech_03': -0.17, 'a2sit_sitzgespraech_04': -0.17,
    'a2sit_sofagespraech_01': 1.24, 'a2sit_sofagespraech_02': -1.02,
    'a2sit_sofagespraech_03': 1.24, 'a2sit_sofagespraech_04': -1.02,
    'a2sit_sofaplausch_01': -0.19, 'a2sit_sofaplausch_04': 0.20,
    'a2sit_sofaruhe_01': 0.33, 'a2sit_sofaruhe_02': 0.32,
    'a2sit_sofaunterhaltung_01': 0.99, 'a2sit_sofaunterhaltung_02': -1.52,
    'a2sit_traurige_unterstuetzung_01': -0.16, 'a2sit_traurige_unterstuetzung_02': 0.64,
    'a2sit_trost_01': 0.47, 'a2sit_trost_02': 0.47,
    'ls_confessing_02': -1.02, 'ls_confessing_03': 0.57,
    'ls_confessing_04': -0.16, 'ls_confessing_05': 0.69, 'ls_confessing_07': 0.69,
    'ls_confessing_10': 0.36, 'ls_confessing_12': 0.36, 'ls_confessing_17': 0.57,
    'rascgal_sit_05': 0.32, 'rascgal_sit_15': 0.29, 'rascgal_sit_16': 0.29, 'rascgal_sit_17': 0.29
  };
  // Leaning-back clips whose back should actually rest against the sofa backrest.
  var SEAT_BACKREST = new Set([
    'rascgal_sit_03', 'rascgal_sit_09', 'a2sit_sofaruhe_01', 'a2sit_sofaruhe_02'
  ]);
  function poseFor(client, name) {
    if (client.showerOn || !/^(living|sofa|bedroom)$/.test(client.sceneName)) return {type: ''};
    if (client.sceneName === 'bedroom') {
      if (/^k70_laptop_bed_/.test(name)) return {type: 'bed_hang', yaw: 0};
      if (name === 'k70_bed_eat_force') return {type: 'bed_hang', yaw: 0};
      if (name === 'reclined') return {type: 'bed_edge', yaw: 0};
      if (/^ls_waking_up_(?:02|04|05)$/.test(name)) return {type: 'bed_floor', yaw: Math.PI};
      if (/^a2lie_bettgefuehl_0[12]$/.test(name)) return {type: 'bed_hang', yaw: 0};
      if (/^a2lie_bettgespraech_0[12]$/.test(name)) return {type: 'bed_edge', yaw: 0};
      if (/^a2lie_bettgespraech_0[34]$/.test(name)) return {type: 'bed_floor', yaw: 0};
      if (/^a2lie_bettgefuehl_0[34]$/.test(name)) return {type: 'bed_edge', yaw: 0};
      if (/^ls_waking_up_(?:01|03|06|07)$/.test(name)) return {type: 'bed_flat', yaw: 0, rotateY: -Math.PI / 2};
      if (/^a2lie_/.test(name) || name === 'sleep') return {type: 'bed_flat', yaw: 0, rotateY: 0};
      return {type: 'floor'};
    }
    if (client.sceneName === 'sofa') {
      if (SOFA_LIE.has(name)) return {type: 'sofa_lie', yaw: 0};
      var sitting = /^a2sit_/.test(name) || /^a2_ausdrucksgespraech_/.test(name) || /^(seated|arms_behind_head|crossleg|reclined)$/.test(name) ||
        /^rascgal_sit_/.test(name) || /^stormi_sit_/.test(name) || /^ls_conversation_sit_/.test(name) ||
        /^ls_confessing_(?:0[1-9]|1[0-3]|16|17)$/.test(name) ||
        /^ls_rejection_(?:0[3-5]|09|1[12])$/.test(name) || /^ls_sit_chair_/.test(name);
      if (sitting) {
        var tune = SEAT_TUNING[name] || {};
        var folded = /^(crossleg|rascgal_sit_(?:10|11|12|13|14|18))$/.test(name);
        return {type: folded ? 'folded' : 'seat',
          yaw: tune.yaw != null ? tune.yaw : (client._pairPoseActive ? 0 : (SEAT_YAW[name] || 0)),
          x: tune.x || 0, y: tune.y || 0, feet: !!tune.feet, back: SEAT_BACKREST.has(name),
          z: tune.z != null ? tune.z : (folded ? -1.12 : -1.02)};
      }
      return {type: 'floor'};
    }
    return {type: 'floor'};
  }
  function homePose(client, name) {
    return poseFor(client, name).type;
  }
  Avatar3DClient.prototype._homeCamera = function (pose, bed, z, width, height, zoom) {
    var cam = this.camera, lying = pose === 'bed_lie' || pose === 'bed_flat' || pose === 'sofa_lie' || pose === 'bed_hang' || pose === 'bed_floor', close = this.view === 'portrait';
    var head = this.bones.b__Head__, aspect = cam.aspect;
    var fx = Number(this._viewFocusX) || 0, fz = Number(this._viewFocusZ) || 0;
    var target = this._homeTarget || (this._homeTarget = new root.THREE.Vector3());
    target.set(fx, lying ? (bed ? .68 : .58) : height * .51, (Number(z) || 0) + fz);
    if (close && head) head.getWorldPosition(target);
    var angle = lying ? (bed ? .87 : .43) : (pose === 'floor' ? .09 : .21);
    var yaw = lying && bed ? .28 : (this.sceneName === 'living' ? -.11 : .07);
    var distance = close ? 1.15 : Math.max(lying ? 3 : height * 2.43,
      (width + .18) * 2 / aspect, lying && bed ? 3.75 : pose === 'seat' ? 3.64 : 0);
    if (close && lying) { angle = 1.36; yaw = bed ? 0 : Math.PI / 2; }
    distance *= zoom || 1;
    cam.fov = close ? 26 : 34;
    cam.position.set(Math.sin(yaw) * Math.cos(angle), Math.sin(angle), Math.cos(yaw) * Math.cos(angle))
      .multiplyScalar(distance).add(target);
    cam.lookAt(target); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);
  };
  Avatar3DClient.prototype._restoreLegFold = function (force) {
    var folds = this._legFold;
    if (!folds || !folds.length) return;
    for (var i = 0; i < folds.length; i++) {
      var f = folds[i];
      // Only undo our own offset; if the mixer already replaced the bone
      // rotation this frame, the stored result no longer matches.  During
      // local fold trials (force=true) restore unconditionally.
      if (force || f.bone.quaternion.angleTo(f.after) < 1e-4) f.bone.quaternion.copy(f.before);
    }
    this._legFold = null;
  };
  Avatar3DClient.prototype._applyLegFold = function (angle, sign) {
    var T = root.THREE, bones = this.bones;
    if (!bones || !(angle > 1e-4)) return false;
    var lt = bones['b__L_Thigh__'], rt = bones['b__R_Thigh__'];
    if (!lt || !rt) return false;
    var axis = this._foldAxis || (this._foldAxis = new T.Vector3());
    var a = this._foldP1 || (this._foldP1 = new T.Vector3());
    var b = this._foldP2 || (this._foldP2 = new T.Vector3());
    lt.getWorldPosition(a); rt.getWorldPosition(b);
    axis.copy(a).sub(b);
    if (axis.lengthSq() < 1e-8) return false;
    axis.normalize();
    var pq = this._foldQ1 || (this._foldQ1 = new T.Quaternion());
    var inv = this._foldQ2 || (this._foldQ2 = new T.Quaternion());
    var dq = this._foldQ3 || (this._foldQ3 = new T.Quaternion());
    var q = this._foldQ4 || (this._foldQ4 = new T.Quaternion());
    var folds = [];
    var names = ['b__L_Thigh__', 'b__R_Thigh__'];
    for (var i = 0; i < names.length; i++) {
      var bone = bones[names[i]];
      if (!bone || !bone.parent) continue;
      var before = bone.quaternion.clone();
      bone.parent.getWorldQuaternion(pq);
      inv.copy(pq).invert();
      dq.setFromAxisAngle(axis, angle * (sign || 1));
      q.copy(inv).multiply(dq).multiply(pq);
      bone.quaternion.premultiply(q);
      folds.push({ bone: bone, before: before, after: bone.quaternion.clone() });
    }
    this._legFold = folds;
    return folds.length > 0;
  };
  Avatar3DClient.prototype._groundFurniturePose = function (info, pose, body, v) {
    if (this._debugYawOverride != null) info = Object.assign({}, info, { yaw: this._debugYawOverride });
    var T = root.THREE, bed = this.sceneName === 'bedroom', self = this;
    var group = this.sceneGroups[this.sceneName], support = group && group.userData.support;
    var floor = this._groundY();
    if (this.showerOn) floor = 0.07;
    this._restoreLegFold();
    var prevPos = this.root.position.clone(), prevYaw = this.root.rotation.y;
    if (this._duoA) { prevPos.x -= this._duoA.x || 0; prevPos.z -= this._duoA.z || 0; prevYaw -= this._duoA.yaw || 0; }
    this.root.position.set(0, 0, 0);
    var yaw = info.yaw || 0;
    var rotY = yaw;
    if (pose === 'bed_flat' && info.rotateY) rotY = yaw + info.rotateY;
    this.root.rotation.set(0, rotY, 0, 'YXZ');
    this.root.scale.setScalar(1);
    this._homeActive = true;
    function upd() {
      self.root.updateMatrixWorld(true);
      if (body.skeleton.update) body.skeleton.update();
    }
    upd();
    this._updateArmFlex();
    upd();
    var idx = this.groundIndices;
    var butt = this.buttIndices && this.buttIndices.length ? this.buttIndices : idx;
    var thigh = this.thighIndices && this.thighIndices.length ? this.thighIndices : [];
    var torso = this.torsoIndices && this.torsoIndices.length ? this.torsoIndices : idx;
    var back = this.backIndices && this.backIndices.length ? this.backIndices : torso;
    var lower = this.lowerIndices && this.lowerIndices.length ? this.lowerIndices : idx;
    function minYOf(list) {
      var m = Infinity;
      for (var i = 0; i < list.length; i++) {
        body.boneTransform(list[i], v); v.applyMatrix4(body.matrixWorld);
        if (v.y < m) m = v.y;
      }
      return isFinite(m) ? m : null;
    }
    function minZOf(list) {
      var m = Infinity;
      for (var i = 0; i < list.length; i++) {
        body.boneTransform(list[i], v); v.applyMatrix4(body.matrixWorld);
        if (v.z < m) m = v.z;
      }
      return isFinite(m) ? m : null;
    }
    function boundsOf(list) {
      var b = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity, minZ: Infinity, maxZ: -Infinity };
      for (var i = 0; i < list.length; i++) {
        body.boneTransform(list[i], v); v.applyMatrix4(body.matrixWorld);
        if (v.x < b.minX) b.minX = v.x; if (v.x > b.maxX) b.maxX = v.x;
        if (v.y < b.minY) b.minY = v.y; if (v.y > b.maxY) b.maxY = v.y;
        if (v.z < b.minZ) b.minZ = v.z; if (v.z > b.maxZ) b.maxZ = v.z;
      }
      return b;
    }
    function bonePos(name) {
      var b = self.bones && self.bones[name];
      if (!b) return null;
      var o = new T.Vector3(); b.getWorldPosition(o); return o;
    }
    function foldThighsToFloor(list, cacheKey) {
      var low = minYOf(list);
      self._lowDebug = { low: low, floor: floor, key: cacheKey };
      if (low == null || low >= floor - 0.005) return { a: 0, s: 1, applied: false };
      var cache = {};
      var bestSign = 1, bestLift = -Infinity; self._foldTests = [];
      for (var si = 0; si < 2; si++) {
        var sgn = si === 0 ? 1 : -1;
        self._restoreLegFold(true);
        if (!self._applyLegFold(0.25, sgn)) continue;
        upd();
        var ly = minYOf(list);
        var lift = (ly != null ? ly : -Infinity) - low;
        self._foldDebug = { low: low, testSign: sgn, testY: ly, lift: lift };
        self._foldTests.push({ sign: sgn, y: ly, lift: lift });
        if (lift > bestLift) { bestLift = lift; bestSign = sgn; }
      }
      self._restoreLegFold(true); upd();
      self._foldAfterRestore = minYOf(list);
      var out = { a: 0, s: 1, applied: false };
      if (bestLift > 0.002) {
        var lo = 0, hi = 0.95;
        for (var it = 0; it < 12; it++) {
          var mid = (lo + hi) / 2;
          self._restoreLegFold(true);
          if (!self._applyLegFold(mid, bestSign)) break;
          upd();
          var my = minYOf(list);
          if (my != null && my < floor + 0.004) lo = mid; else hi = mid;
        }
        self._restoreLegFold(true); upd();
        if (hi > 0.008 && self._applyLegFold(hi, bestSign)) {
          upd();
          var after = minYOf(list);
          if (after != null && after > low + 0.003) out = { a: hi, s: bestSign, applied: true };
          else { self._restoreLegFold(true); upd(); }
        } else { self._restoreLegFold(true); upd(); }
      }
      cache[cacheKey] = out; self._foldDebug = { low: low, tests: self._foldTests, bestSign: bestSign, bestLift: bestLift, out: out, afterRestore: self._foldAfterRestore, finalLow: minYOf(list) };
      return out;
    }
    var top = bed ? 0.55 : 0.44;
    var centerZ = bed ? -1.50 : -1.13;
    var edgeZ = bed ? -0.40 : -0.68;
    group.position.set(0, 0, 0);
    group.scale.setScalar(1);
    support.scale.set(1, 1, 1);
    support.visible = true;
    var shade = group.userData.shade, contact = group.userData.contact;
    var focusZ = 0, camPose = pose, camZoom = 1;
    var startPen = null, finalPen = null, guard = 0, foldUsed = false, debugDy = 0, debugDz = 0;

    if (pose === 'seat' || pose === 'folded') {
      var sink = 0.005;
      // The whole seat contact set (all buttocks + upper thighs, or folded legs)
      // defines the cushion contact plane.  Using only sampled vertices left
      // individual glute/thigh surfaces up to 24 mm inside the upholstery.
      var contactSet = (typeof this.seatIndices !== 'undefined' && this.seatIndices && this.seatIndices.length) ? this.seatIndices : butt.concat(thigh);
      var by = minYOf(contactSet); if (by == null) by = minYOf(butt); if (by == null) by = minYOf(idx);
      this.root.position.y = (top - sink) - by;
      upd();
      var pv = bonePos('b__Pelvis__') || new T.Vector3();
      var targetZ = info.z != null ? info.z : -1.02;
      this.root.position.x = (info.x || 0) - pv.x;
      this.root.position.z = targetZ - pv.z;
      upd();
      var lowY = minYOf(lower);
      var compact = pose === 'folded' || (lowY != null && lowY > floor + 0.10);
      var hv = bonePos('b__Head__');
      var pv2 = bonePos('b__Pelvis__') || pv;
      var reclined = !!info.back || (hv && (hv.z - pv2.z) < -0.17);
      if (compact || reclined) {
        var desiredBack = reclined ? -1.555 : -1.50;
        var bz = minZOf(back);
        if (bz != null) { this.root.position.z += desiredBack - bz; upd(); }
      }
      if (!compact) {
        var fkey = (this.currentClip || '') + '|' + pose + '|' + Math.round((info.yaw || 0) * 100) / 100;
        var fr = foldThighsToFloor(lower, fkey);
        foldUsed = !!fr.applied;
      }
      var fIdx = this._furnitureIndices();
      upd();
      var pen = furniturePenetration(body, fIdx, 'sofa', floor);
      startPen = pen && pen.body ? { depth: pen.body.depth, region: pen.body.region, restY: pen.body.restY, y: pen.body.y, z: pen.body.z } : null;
      var y0 = this.root.position.y, z0 = this.root.position.z, seatShift = 0;
      while (pen && pen.body && pen.body.depth > 0.007 && guard++ < 16) {
        var w = pen.body;
        if (w.region === 'sofa_back') {
          var fwd = Math.min(0.14, (-1.56) - w.z + 0.008);
          if (fwd > 0.002) this.root.position.z += fwd;
          else break;
        } else if (w.region === 'sofa_arm') {
          var inward = (w.x >= 0 ? -1 : 1) * Math.min(0.14, w.depth + 0.012);
          this.root.position.x += inward;
        } else if (w.region === 'sofa_seat') {
          // Soft upholstery: allow at most a few millimetres of cushion
          // compression; anything deeper is slid clear or lifted so no body
          // part visibly disappears into the seat.
          if (compact && w.restY < 0.68 && w.depth > 0.010 && w.z > -1.16 && seatShift < 0.26) {
            var shc = Math.min(0.10, w.depth + 0.008, 0.26 - seatShift);
            if (shc > 0.002) { this.root.position.z += shc; seatShift += shc; }
            else if (w.depth > 0.008) this.root.position.y += Math.min(0.03, w.depth - 0.005);
            else break;
          } else if (w.depth > 0.008) {
            var liftSeat = Math.min(0.035, w.depth - 0.005);
            if (liftSeat > 0.001) this.root.position.y += liftSeat;
            else break;
          } else break;
        } else {
          // Legs/feet at the sofa front/base: slide toward the front edge just
          // enough to clear the lower sofa box, keeping the pelvis on the cushion.
          if (seatShift < 0.88) {
            var sh2 = Math.min(0.10, w.depth + 0.018, 0.88 - seatShift);
            if (sh2 > 0.002) { this.root.position.z += sh2; seatShift += sh2; }
            else break;
          } else break;
        }
        upd();
        pen = furniturePenetration(body, fIdx, 'sofa', floor);
      }
      if (pen && pen.floor && pen.floor.depth > 0.012) {
        // Never leave a dangling foot below the floor plane.
        this.root.position.y += Math.min(0.11, pen.floor.depth + 0.003);
        upd();
        pen = furniturePenetration(body, fIdx, 'sofa', floor);
      }
      finalPen = pen;
      debugDy = Math.round((this.root.position.y - y0) * 1000) / 1000;
      debugDz = Math.round((this.root.position.z - z0) * 1000) / 1000;
      var fp = bonePos('b__Pelvis__') || pv;
      focusZ = fp.z + 0.16;
      if (shade) { shade.visible = true; shade.scale.set(1, 1, 1); shade.position.z = focusZ - 0.16; }
      if (contact) { contact.visible = true; contact.position.z = focusZ; }
    } else if (pose === 'sofa_lie') {
      var b0 = boundsOf(idx);
      this.root.position.x = (info.x || 0) - (b0.minX + b0.maxX) / 2;
      this.root.position.z = centerZ + (info.z || 0) - (b0.minZ + b0.maxZ) / 2;
      upd();
      var cy = minYOf(torso); if (cy == null) cy = minYOf(idx);
      this.root.position.y = (top + 0.003) - cy;
      upd();
      var fIdx2 = this._furnitureIndices();
      var pen2 = furniturePenetration(body, fIdx2, 'sofa', floor);
      startPen = pen2 && pen2.body ? { depth: pen2.body.depth, region: pen2.body.region, restY: pen2.body.restY, y: pen2.body.y, z: pen2.body.z } : null;
      var lieFoldDone = false;
      while (pen2 && pen2.body && pen2.body.depth > 0.008 && guard++ < 12) {
        var w2 = pen2.body;
        if (w2.restY < 0.95 && !lieFoldDone && w2.region !== 'sofa_back') {
          var bestA = 0, bestS = 0, bestD = w2.depth;
          var fcache = this._sofaFoldCache || (this._sofaFoldCache = {});
          var fkey2 = (this.currentClip || '') + '|' + Math.round((info.yaw || 0) * 100) / 100;
          var fc = fcache[fkey2];
          if (fc && !fc.fail) {
            this._restoreLegFold(true);
            if (this._applyLegFold(fc.a, fc.s)) {
              upd();
              var pc = furniturePenetration(body, fIdx2, 'sofa', floor);
              var dc = pc && pc.body ? pc.body.depth : 0;
              if (dc <= 0.009) { bestA = fc.a; bestS = fc.s; bestD = dc; }
              else this._restoreLegFold(true);
            }
          }
          if (!bestS && !(fc && fc.fail)) {
            var cands = [0.3, 0.45, 0.6, 0.75, 0.9, 1.05];
            for (var si2 = 0; si2 < 2 && bestD > 0.009; si2++) {
              var sgn2 = si2 === 0 ? 1 : -1;
              for (var ci = 0; ci < cands.length; ci++) {
                this._restoreLegFold(true);
                if (!this._applyLegFold(cands[ci], sgn2)) continue;
                upd();
                var p3 = furniturePenetration(body, fIdx2, 'sofa', floor);
                var d3 = p3 && p3.body ? p3.body.depth : 0;
                if (d3 < bestD - 0.004) { bestD = d3; bestA = cands[ci]; bestS = sgn2; if (d3 <= 0.009) break; }
              }
            }
            if (bestS) fcache[fkey2] = { a: bestA, s: bestS };
            else fcache[fkey2] = { fail: true };
          }
          this._restoreLegFold(true);
          if (bestS) { this._applyLegFold(bestA, bestS); upd(); lieFoldDone = true; foldUsed = true; }
          else { this.root.position.y += Math.min(0.02, Math.max(0.001, w2.depth - 0.008)); upd(); }
        } else if (w2.region === 'sofa_back') {
          var fwd2 = Math.min(0.12, (-1.56) - w2.z + 0.008);
          if (fwd2 > 0.002) this.root.position.z += fwd2; else this.root.position.y += Math.min(0.02, Math.max(0.001, w2.depth - 0.008));
          upd();
        } else {
          this.root.position.y += Math.min(0.02, Math.max(0.001, w2.depth - 0.008));
          upd();
        }
        pen2 = furniturePenetration(body, fIdx2, 'sofa', floor);
      }
      if (pen2 && pen2.floor && pen2.floor.depth > 0.014) {
        this.root.position.y += Math.min(0.025, pen2.floor.depth + 0.002);
        upd(); pen2 = furniturePenetration(body, fIdx2, 'sofa', floor);
      }
      finalPen = pen2;
      var bl = boundsOf(idx);
      focusZ = (bl.minZ + bl.maxZ) / 2;
      if (shade) { shade.visible = true; shade.scale.set(1, 2.4, 1); shade.position.z = centerZ; }
      if (contact) contact.visible = false;
    } else if (pose === 'bed_edge') {
      var sinkB = 0.005;
      var byB = minYOf(butt); if (byB == null) byB = minYOf(idx);
      this.root.position.y = (top - sinkB) - byB;
      upd();
      var pvB = bonePos('b__Pelvis__') || new T.Vector3();
      this.root.position.x = (info.x || 0) - pvB.x;
      this.root.position.z = (edgeZ + 0.11) - pvB.z;
      upd();
      var frB = foldThighsToFloor(lower, (this.currentClip || '') + '|bed_edge|' + Math.round((info.yaw || 0) * 100) / 100);
      foldUsed = !!frB.applied;
      var fIdx3 = this._furnitureIndices();
      upd();
      var pen3 = furniturePenetration(body, fIdx3, 'bedroom', floor);
      startPen = pen3 && pen3.body ? { depth: pen3.body.depth, region: pen3.body.region, restY: pen3.body.restY, y: pen3.body.y, z: pen3.body.z } : null;
      var bedShift = 0, y0b = this.root.position.y, z0b = this.root.position.z;
      while (pen3 && pen3.body && pen3.body.depth > 0.008 && guard++ < 12) {
        var w3 = pen3.body;
        if (w3.z < edgeZ + 0.06 && bedShift < 0.20) {
          var sh3 = Math.min(0.08, w3.depth + 0.015, 0.20 - bedShift);
          if (sh3 > 0.002) { this.root.position.z += sh3; bedShift += sh3; }
          else this.root.position.y += Math.min(0.02, Math.max(0.001, w3.depth - 0.008));
        } else if (w3.z < edgeZ + 0.06) {
          this.root.position.y += Math.min(0.02, Math.max(0.001, w3.depth - 0.008));
        } else {
          this.root.position.z += Math.min(0.08, w3.depth + 0.01);
        }
        upd();
        pen3 = furniturePenetration(body, fIdx3, 'bedroom', floor);
      }
      if (pen3 && pen3.floor && pen3.floor.depth > 0.014) {
        this.root.position.y += Math.min(0.025, pen3.floor.depth + 0.002);
        upd(); pen3 = furniturePenetration(body, fIdx3, 'bedroom', floor);
      }
      finalPen = pen3;
      debugDy = Math.round((this.root.position.y - y0b) * 1000) / 1000;
      debugDz = Math.round((this.root.position.z - z0b) * 1000) / 1000;
      var fpB = bonePos('b__Pelvis__') || pvB;
      focusZ = fpB.z;
      camPose = 'seat';
      if (shade) { shade.visible = true; shade.scale.set(1, 1, 1); shade.position.z = focusZ; }
      if (contact) contact.visible = false;
    } else if (pose === 'bed_hang') {
      var sinkH = 0.005;
      var contactH = torso.concat(butt);
      var byH = minYOf(contactH); if (byH == null) byH = minYOf(butt); if (byH == null) byH = minYOf(idx);
      this.root.position.y = (top - sinkH) - byH;
      upd();
      var pvH = bonePos('b__Pelvis__') || new T.Vector3();
      this.root.position.x = (info.x || 0) - pvH.x;
      this.root.position.z = 0;
      upd();
      var bH = boundsOf(idx);
      this.root.position.z = centerZ + (info.z || 0) - (bH.minZ + bH.maxZ) / 2;
      upd();
      var fIdx4 = this._furnitureIndices();
      function lowMinZ4() {
        var m = Infinity;
        for (var ii = 0; ii < fIdx4.length; ii++) {
          body.boneTransform(fIdx4[ii], v); v.applyMatrix4(body.matrixWorld);
          if (v.y < top - 0.12 && v.z < m) m = v.z;
        }
        return m;
      }
      var lm = lowMinZ4();
      if (isFinite(lm) && lm < edgeZ + 0.045) { this.root.position.z += (edgeZ + 0.045 - lm); upd(); }
      var pen4 = furniturePenetration(body, fIdx4, 'bedroom', floor);
      startPen = pen4 && pen4.body ? { depth: pen4.body.depth, region: pen4.body.region, restY: pen4.body.restY, y: pen4.body.y, z: pen4.body.z } : null;
      var hangShift = 0, y0h = this.root.position.y, z0h = this.root.position.z;
      while (pen4 && pen4.body && pen4.body.depth > 0.008 && guard++ < 28) {
        var w4 = pen4.body;
        if (w4.y < top - 0.10 && w4.z < edgeZ + 0.045 && hangShift < 0.95) {
          // A leg/foot hanging below the mattress still lies over the bed footprint:
          // slide the whole pose toward the foot edge until the legs hang free.
          var sh4 = Math.min(0.12, (edgeZ + 0.05) - w4.z, 0.95 - hangShift);
          if (sh4 > 0.002) { this.root.position.z += sh4; hangShift += sh4; }
          else this.root.position.y += Math.min(0.02, Math.max(0.001, w4.depth - 0.009));
        } else if (w4.y < top - 0.10) {
          this.root.position.z += Math.min(0.10, w4.depth + 0.01);
        } else if (w4.depth > 0.008) {
          this.root.position.y += Math.min(0.03, w4.depth - 0.006);
        } else {
          break;
        }
        upd();
        pen4 = furniturePenetration(body, fIdx4, 'bedroom', floor);
      }
      if (pen4 && pen4.floor && pen4.floor.depth > 0.016) {
        this.root.position.y += Math.min(0.02, pen4.floor.depth);
        upd(); pen4 = furniturePenetration(body, fIdx4, 'bedroom', floor);
      }
      finalPen = pen4;
      debugDy = Math.round((this.root.position.y - y0h) * 1000) / 1000;
      debugDz = Math.round((this.root.position.z - z0h) * 1000) / 1000;
      var bH2 = boundsOf(idx);
      focusZ = (bH2.minZ + bH2.maxZ) / 2;
      camPose = 'bed_flat'; camZoom = 1.22;
      if (shade) { shade.visible = true; shade.scale.set(1, 3.2, 1); shade.position.z = centerZ; }
      if (contact) contact.visible = false;
    } else if (pose === 'bed_flat' || pose === 'bed_floor') {
      this.root.position.z = 0; this.root.position.x = 0; upd();
      var bF = boundsOf(idx);
      this.root.position.x = (info.x || 0) - (bF.minX + bF.maxX) / 2;
      var pvF = bonePos('b__Pelvis__') || new T.Vector3();
      var targetP = pose === 'bed_floor' ? -1.50 : -1.45;
      this.root.position.z = targetP - pvF.z;
      upd();
      var bF1 = boundsOf(idx);
      if (bF1.maxZ > -0.43) {
        var dzF = -0.43 - bF1.maxZ;
        if (bF1.minZ + dzF >= -2.56) { this.root.position.z += dzF; upd(); bF1 = boundsOf(idx); }
      }
      if (bF1.minZ < -2.56) {
        var dzF2 = -2.56 - bF1.minZ;
        if (bF1.maxZ + dzF2 <= -0.43) { this.root.position.z += dzF2; upd(); bF1 = boundsOf(idx); }
      }
      var byF = minYOf(idx); if (byF == null) byF = minYOf(idx);
      this.root.position.y = (top + 0.003) - byF;
      upd();
      var fIdx5 = this._furnitureIndices();
      var pen5 = furniturePenetration(body, fIdx5, 'bedroom', floor);
      startPen = pen5 && pen5.body ? { depth: pen5.body.depth, region: pen5.body.region, restY: pen5.body.restY, y: pen5.body.y, z: pen5.body.z } : null;
      var y0f = this.root.position.y, z0f = this.root.position.z;
      while (pen5 && pen5.body && pen5.body.depth > 0.008 && guard++ < 10) {
        this.root.position.y += Math.min(0.04, Math.max(0.001, pen5.body.depth - 0.006));
        upd(); pen5 = furniturePenetration(body, fIdx5, 'bedroom', floor);
      }
      if (pen5 && pen5.floor && pen5.floor.depth > 0.014) {
        this.root.position.y += Math.min(0.03, pen5.floor.depth + 0.002);
        upd(); pen5 = furniturePenetration(body, fIdx5, 'bedroom', floor);
      }
      finalPen = pen5;
      debugDy = Math.round((this.root.position.y - y0f) * 1000) / 1000;
      debugDz = Math.round((this.root.position.z - z0f) * 1000) / 1000;
      var fpF = bonePos('b__Pelvis__') || pvF;
      focusZ = fpF.z;
      camPose = 'bed_flat';
      if (shade) { shade.visible = true; shade.scale.set(1, 3.2, 1); shade.position.z = centerZ; }
      if (contact) contact.visible = false;
    } else {
      // Floor pose in sofa/bedroom: use all lower-body vertices (not only the
      // sparse ground sample) so no knee, ankle or toe penetrates the floor,
      // and keep the whole body clear in front of the sofa/bed footprint.
      var floorIdxAll = this._furnitureIndices();
      var bFloor = boundsOf(floorIdxAll && floorIdxAll.length ? floorIdxAll : idx);
      var pvFloor = bonePos('b__Pelvis__') || new T.Vector3();
      this.root.position.x = -pvFloor.x;
      this.root.position.y = floor - bFloor.minY;
      var frontZ = Math.max(0, edgeZ + 0.10 - bFloor.minZ);
      this.root.position.z = frontZ;
      upd();
      // Re-evaluate after x/z alignment in case a hanging limb changed extrema.
      var bFloor2 = boundsOf(floorIdxAll && floorIdxAll.length ? floorIdxAll : idx);
      if (bFloor2.minY < floor - 0.002) { this.root.position.y += floor - bFloor2.minY; }
      focusZ = frontZ;
      camPose = 'floor';
      if (shade) shade.visible = false;
      if (contact) { contact.visible = true; contact.position.z = focusZ; }
    }
    // Smooth root transform when the pose family or clip changes (stand <-> seat <-> lie),
    // so activity/scene transitions do not teleport while the animation cross-fades.
    var nowMs = (typeof performance !== 'undefined' ? performance.now() : Date.now());
    var gkey = pose + '|' + (this.currentClip || '') + '|' + this.sceneName;
    if (!this._debugPaused && !this._debugNoSmooth && this._groundKey && this._groundKey !== gkey && this._groundPrevValid) {
      this._groundBlend = { fromX: prevPos.x, fromY: prevPos.y, fromZ: prevPos.z, fromYaw: prevYaw,
        start: nowMs, dur: 420 };
    }
    this._groundKey = gkey; this._groundPrevValid = true;
    if (!this._debugPaused && !this._debugNoSmooth && this._groundBlend) {
      var bl = this._groundBlend, u = Math.max(0, Math.min(1, (nowMs - bl.start) / bl.dur));
      var su = u * u * (3 - 2 * u);
      this.root.position.x = bl.fromX + (this.root.position.x - bl.fromX) * su;
      this.root.position.y = bl.fromY + (this.root.position.y - bl.fromY) * su;
      this.root.position.z = bl.fromZ + (this.root.position.z - bl.fromZ) * su;
      var tyaw = this.root.rotation.y, dyaw = tyaw - bl.fromYaw;
      while (dyaw > Math.PI) dyaw -= Math.PI * 2; while (dyaw < -Math.PI) dyaw += Math.PI * 2;
      this.root.rotation.y = bl.fromYaw + dyaw * su;
      if (u >= 1) this._groundBlend = null;
    } else if (this._debugPaused || this._debugNoSmooth) {
      this._groundBlend = null;
    }
    upd();
    var fb = boundsOf(idx);
    this._lastBounds = { minX: fb.minX, maxX: fb.maxX, minY: fb.minY, maxY: fb.maxY, minZ: fb.minZ, maxZ: fb.maxZ };
    this._lastGroundDebug = { pose: pose, dy: debugDy, dz: debugDz, guard: guard, fold: foldUsed,
      foldInfo: this._foldDebug || null, lowInfo: this._lowDebug || null,
      start: startPen, end: finalPen && finalPen.body ? { depth: finalPen.body.depth, region: finalPen.body.region, y: finalPen.body.y } : null };
    this._homeCamera(camPose, bed, focusZ, Math.max(0.5, fb.maxX - fb.minX), Math.max(0.5, fb.maxY), camZoom);
  };
  Avatar3DClient.prototype._groundPose = function () {
    var body = this.bodyMesh;
    if (!body || !body.skeleton || !this.groundIndices || !this.root) return;
    var T = root.THREE, v = this._groundVec || (this._groundVec = new T.Vector3());
    this._pairPoseActive = !!((this.duo && this.duo.pairId) || (this.compAction && this.compAction.pairId));
    var info = poseFor(this, this.currentClip), pose = info.type, bed = this.sceneName === 'bedroom';
    if (pose && !this.virtualCylinder && this.sceneGroups && this.sceneGroups[this.sceneName]
        && this.sceneGroups[this.sceneName].userData.support) {
      this._groundFurniturePose(info, pose, body, v);
      return;
    }
    var bathAnchor = (!this.virtualCylinder && this.sceneName === 'bathroom' && this._bathAnchorFor)
      ? this._bathAnchorFor(this.currentClip, this.sceneEffect || '') : null;
    this._bathAnchorCurrent = bathAnchor;
    var sceneAnchor = (!this.virtualCylinder && bathAnchor == null && this._sceneAnchorFor)
      ? this._sceneAnchorFor(this.currentClip, 'primary') : null;
    this._sceneAnchorCurrent = sceneAnchor;
    if (bathAnchor) {
      this._viewFocusX = bathAnchor.focusX != null ? Number(bathAnchor.focusX) : Number(bathAnchor.x) || 0;
      this._viewFocusZ = bathAnchor.focusZ != null ? Number(bathAnchor.focusZ) : Number(bathAnchor.z) || 0;
      this._viewCamLift = bathAnchor.slot === 'tub' ? 0.50 : 0;
      this._viewCamYaw = 0; this._viewCamElev = 0; this._viewFocusY = null;
    } else if (sceneAnchor) {
      this._viewFocusX = sceneAnchor.focusX != null ? Number(sceneAnchor.focusX) : Number(sceneAnchor.x) || 0;
      this._viewFocusZ = sceneAnchor.focusZ != null ? Number(sceneAnchor.focusZ) : Number(sceneAnchor.z) || 0;
      this._viewCamLift = Number(sceneAnchor.camLift) || 0;
      this._viewCamYaw = Number(sceneAnchor.camYaw) || 0;
      this._viewCamElev = Number(sceneAnchor.camElev) || 0;
      this._viewFocusY = sceneAnchor.focusY != null ? Number(sceneAnchor.focusY) : null;
    } else {
      this._viewFocusX = 0; this._viewFocusZ = 0; this._viewCamLift = 0; this._viewCamYaw = 0;
      this._viewCamElev = 0; this._viewFocusY = null;
    }
    var lying = pose === 'bed_lie', lyingLike = lying || pose === 'bed_flat' || pose === 'sofa_lie';
    var seated = pose === 'seat', cylinder = this.virtualCylinder;
    var group = pose && this.sceneGroups[this.sceneName], support = group && group.userData.support;
    var scale = this.root.scale.x, seatMin = Infinity;
    var across = !bed && /^rascgal_sit_0[126]$/.test(this.currentClip);
    if (pose || this._homeActive) {
      this.root.rotation.set(lying ? -Math.PI / 2 : 0, ((lying && !bed) || across) ? Math.PI / 2 : 0, 0, 'YXZ');
      scale = cylinder && pose ? Math.min(this.cylH / 2.05, this.cylD / (pose === 'floor' ? 1.25 : bed ? 3.32 : 2.94)) : scale;
      if (pose) this.root.scale.setScalar(scale);
      this._homeActive = !!pose;
    }
    if (bathAnchor) {
      this.root.rotation.set(0, Number(bathAnchor.yaw) || 0, 0, 'YXZ');
      this._homeActive = false;
    } else if (sceneAnchor) {
      this.root.rotation.set(0, Number(sceneAnchor.yaw) || 0, 0, 'YXZ');
      this._homeActive = false;
    }
    this.root.updateMatrixWorld(true);
    this._updateArmFlex();
    if (body.skeleton.update) body.skeleton.update();
    var idx = this.groundIndices, minY = Infinity, minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity, maxY = -Infinity;
    for (var i = 0; i < idx.length; i++) {
      body.boneTransform(idx[i], v);
      v.applyMatrix4(body.matrixWorld);
      if (seated && v.y < seatMin) {
        var restY = body.geometry.attributes.position.getY(idx[i]);
        if (restY > .84 && restY < 1.10) seatMin = v.y;
      }
      if (v.y < minY) minY = v.y;
      if (v.y > maxY) maxY = v.y;
      if (v.x < minX) minX = v.x;
      if (v.x > maxX) maxX = v.x;
      if (v.z < minZ) minZ = v.z;
      if (v.z > maxZ) maxZ = v.z;
    }
    if (!isFinite(minY)) return;
    if (!pose && !this.virtualCylinder && this._furnitureIndices) {
      var fIdxFloor = this._furnitureIndices();
      for (var fk = 0; fk < fIdxFloor.length; fk++) {
        body.boneTransform(fIdxFloor[fk], v); v.applyMatrix4(body.matrixWorld);
        if (v.y < minY) minY = v.y;
      }
    }
    var floor = this._groundY();
    if (this.showerOn) floor = 0.07;
    else if (bathAnchor && bathAnchor.slot === 'tub') floor = 0.110;
    if (bathAnchor && bathAnchor.floorY != null) floor = Number(bathAnchor.floorY);
    if (sceneAnchor && sceneAnchor.floorY != null) floor = Number(sceneAnchor.floorY);
    var dy = floor - minY, dx = 0, dz = 0;
    // Keep the pelvis over the pedestal/mat centre even if a source clip carries
    // lateral pelvis/scene offsets; vertical pose motion stays untouched.
    var pelvis = this.bones && this.bones['b__Pelvis__'];
    if (pelvis) {
      var pv = this._groundPelvis || (this._groundPelvis = new T.Vector3());
      pelvis.getWorldPosition(pv);
      dx = -pv.x; dz = -pv.z;
      if (bathAnchor) { dx += Number(bathAnchor.x) || 0; dz += Number(bathAnchor.z) || 0; }
      if (sceneAnchor) { dx += Number(sceneAnchor.x) || 0; dz += Number(sceneAnchor.z) || 0; }
    }
    var focusZ = 0;
    if (support) {
      // Transform the furniture and its occupant together on the turntable.
      var center = bed ? -1.50 : -1.13, edge = bed ? -.40 : -.68;
      var base = bed ? .55 : .44, raised = lyingLike || pose === 'folded';
      var offset = cylinder ? -center : 0;
      group.scale.setScalar(scale);
      group.position.set(0, cylinder ? floor : 0, offset * scale);
      if (group.userData.cylinder !== cylinder) {
        group.userData.cylinder = cylinder;
        group.children.forEach(function (obj) { obj.visible = !cylinder || obj === support; });
      }
      support.visible = !cylinder || pose !== 'floor';
      var surface = base;
      if (seated && isFinite(seatMin)) {
        surface = Math.max(.31, Math.min(.60, (seatMin - minY) / scale + (cylinder ? 0 : floor)));
      }
      support.scale.y = surface / base;
      var shade = group.userData.shade;
      shade.visible = pose !== 'floor';
      shade.scale.set(lyingLike && !bed ? 2.5 : 1, lyingLike && bed ? 3.2 : 1, 1);
      shade.position.z = seated ? edge - .29 : center;
      if (raised) {
        dy = (cylinder ? floor : 0) + surface * scale - minY;
        dx = -(minX + maxX) / 2;
        focusZ = (center + offset) * scale;
        dz = focusZ - (minZ + maxZ) / 2;
      } else if (seated) {
        dz += (edge - .31 + offset) * scale;
        focusZ = (edge - .16 + offset) * scale;
      } else if (!cylinder) {
        focusZ = Math.max(0, edge + .10 - minZ - dz);
        dz += focusZ;
      }
      if (group.userData.contact) {
        group.userData.contact.visible = !raised && !cylinder;
        group.userData.contact.position.z = seated ? edge + .19 : focusZ;
      }
    }
    this.root.position.x += dx; this.root.position.y += dy; this.root.position.z += dz;
    this.root.updateMatrixWorld(true);
    this._lastBounds = { minX: minX + dx, maxX: maxX + dx, minY: floor, maxY: maxY + dy, minZ: minZ + dz, maxZ: maxZ + dz };
    if (support && !cylinder) {
      this._homeCamera(pose, bed, focusZ, maxX - minX, maxY + dy);
      return;
    }
    this._fitCamera({ minX: minX + dx, maxX: maxX + dx, minY: floor, maxY: maxY + dy, minZ: minZ + dz, maxZ: maxZ + dz });
  };
  function furniturePenetration(body, indices, scene, floor) {
    var T = root.THREE, v = new T.Vector3(), pos = body.geometry.attributes.position;
    var worst = { depth: 0 }, legs = { depth: 0 }, floorPen = { depth: 0 };
    function consider(target, depth, vi, region) {
      if (depth > target.depth) {
        target.depth = depth; target.region = region; target.restY = pos.getY(vi);
        target.x = v.x; target.y = v.y; target.z = v.z;
      }
    }
    function box(x, y, z, x0, x1, y0, y1, z0, z1) {
      if (x <= x0 || x >= x1 || y <= y0 || y >= y1 || z <= z0 || z >= z1) return 0;
      return Math.min(x - x0, x1 - x, y - y0, y1 - y, z - z0, z1 - z);
    }
    for (var i = 0; i < indices.length; i++) {
      var vi = indices[i];
      body.boneTransform(vi, v); v.applyMatrix4(body.matrixWorld);
      var restY = pos.getY(vi), x = v.x, y = v.y, z = v.z, region = '', depth = 0, d;
      if (scene === 'sofa') {
        d = box(x, y, z, -1.12, 1.12, 0.28, 0.44, -1.58, -0.68); if (d > depth) { depth = d; region = 'sofa_seat'; }
        d = box(x, y, z, -1.265, 1.265, 0.105, 0.285, -1.76, -0.67); if (d > depth) { depth = d; region = 'sofa_lower'; }
        d = box(x, y, z, -1.19, 1.19, 0.005, 0.135, -1.69, -0.75); if (d > depth) { depth = d; region = 'sofa_base'; }
        d = Math.max(box(x, y, z, 1.12, 1.28, 0.15, 0.63, -1.755, -0.675), box(x, y, z, -1.28, -1.12, 0.15, 0.63, -1.755, -0.675)); if (d > depth) { depth = d; region = 'sofa_arm'; }
        d = box(x, y, z, -1.12, 1.12, 0.275, 0.925, -1.795, -1.585); if (d > depth) { depth = d; region = 'sofa_back'; }
      } else if (scene === 'bedroom') {
        d = box(x, y, z, -0.98, 0.98, 0.35, 0.55, -2.60, -0.40); if (d > depth) { depth = d; region = 'bed_topper'; }
        d = box(x, y, z, -1.02, 1.02, 0.12, 0.35, -2.63, -0.37); if (d > depth) { depth = d; region = 'bed_mattress'; }
        d = box(x, y, z, -0.93, 0.93, 0.005, 0.145, -2.54, -0.46); if (d > depth) { depth = d; region = 'bed_frame'; }
      }
      if (depth > 0) {
        consider(worst, depth, vi, region);
        if (restY < 0.95) consider(legs, depth, vi, region);
      }
      if (y < floor - 0.02) {
        var fd = floor - y;
        if (fd > floorPen.depth) { floorPen.depth = fd; floorPen.restY = restY; floorPen.x = x; floorPen.y = y; floorPen.z = z; }
      }
    }
    function pack(o) {
      if (!(o.depth > 0)) return null;
      return { depth: Math.round(o.depth * 10000) / 10000, region: o.region || 'floor',
        restY: Math.round((o.restY || 0) * 1000) / 1000,
        x: Math.round((o.x || 0) * 1000) / 1000, y: Math.round((o.y || 0) * 1000) / 1000, z: Math.round((o.z || 0) * 1000) / 1000 };
    }
    return { body: pack(worst), legs: pack(legs), floor: pack(floorPen) };
  }
  Avatar3DClient.prototype._furnitureIndices = function () {
    var body = this.bodyMesh;
    if (!body) return [];
    if (!this._furnitureIdx || this._furnitureIdxBody !== body) {
      var pos = body.geometry.attributes.position, n = pos.count, idx = [];
      for (var i = 0; i < n; i++) {
        if (pos.getY(i) <= 1.08 || i % 2 === 0) idx.push(i);
      }
      this._furnitureIdx = idx;
      this._furnitureIdxBody = body;
    }
    return this._furnitureIdx;
  };
  Avatar3DClient.prototype._furniturePenetration = function (scene) {
    var body = this.bodyMesh, idx = this._furnitureIndices();
    if (!body || !body.skeleton || !idx.length) return null;
    return furniturePenetration(body, idx, scene, this._groundY());
  };
  Avatar3DClient.prototype.scanFurniture = function (clips, scene, fracs) {
    if (!this.bodyMesh || !this.clipMap || !this.mixer || !this.sceneGroups || !this.sceneGroups[scene]) return [];
    fracs = (Array.isArray(fracs) && fracs.length ? fracs : [0.15, 0.4, 0.65, 0.9]);
    var prevScene = this.sceneName, prevClip = this.currentClip, prevTime = this.action ? this.action.time : 0;
    this._debugNoSmooth = true; this._groundBlend = null;
    this._aptScanLocal = true;
    this.setScene(scene);
    this._restoreLegFold();
    this._seatFoldCache = {}; this._sofaFoldCache = {}; this._furnitureFoldCache = {};
    this.mixer.stopAllAction();
    this.action = null; this.prevAction = null; this.currentClip = ''; this._playingPose = '';
    var out = [];
    for (var ci = 0; ci < clips.length; ci++) {
      var name = clips[ci];
      var clipObj = this.clipMap[name];
      if (!clipObj) { out.push({ clip: name, missing: true }); continue; }
      this._restoreLegFold();
      this._seatFoldCache = {}; this._sofaFoldCache = {}; this._furnitureFoldCache = {};
      this.mixer.stopAllAction();
      this.action = null; this.prevAction = null; this.currentClip = ''; this._playingPose = '';
      this._play(name, 0, 0.016, true);
      if (!this.action || this.currentClip !== name) { out.push({ clip: name, missing: true }); continue; }
      var dur = Math.max(0.05, clipObj.duration || 1), bodyMax = null, legsMax = null, floorMax = null, worstAt = null, midBones = null;
      var fitAgg = null, bathAgg = null;
      var contact = { maxButt: -Infinity, minButt: Infinity, maxFeet: -Infinity, minFeet: Infinity, maxTorso: -Infinity, minTorso: Infinity, maxLow: -Infinity };
      for (var fi = 0; fi < fracs.length; fi++) {
        var frac = fracs[fi];
        this._restoreLegFold();
        this.action.time = Math.max(0, Math.min(dur - 0.001, dur * frac));
        this.mixer.update(0);
        this._groundPose();
        this.root.updateMatrixWorld(true);
        if (scene === 'kitchen' || scene === 'study' || scene === 'sauna') {
          if (this._syncStationSeats) this._syncStationSeats();
          var fm = this.getSceneFitMetrics ? this.getSceneFitMetrics('primary') : null;
          if (fm) {
            if (!fitAgg) fitAgg = { collisions: {}, collisionMax: 0, floorMaxDepth: 0, floorMinGap: Infinity,
              seatGapMin: Infinity, seatGapMax: -Infinity, seatGapAbs: 0, seatGapActualMin: Infinity,
              seatGapActualMax: -Infinity, seatGapActualAbs: 0, seatTarget: fm.seatTarget, seatActualTop: fm.seatActualTop,
              anchor: fm.anchor };
            for (var ck in (fm.collisions || {})) {
              var cdep = Number((fm.collisions[ck] || {}).depth || 0);
              if (cdep > (fitAgg.collisions[ck] || 0)) fitAgg.collisions[ck] = Math.round(cdep * 10000) / 10000;
              if (cdep > fitAgg.collisionMax) { fitAgg.collisionMax = Math.round(cdep * 10000) / 10000; fitAgg.collisionWorst = { name: ck, at: frac, detail: fm.collisions[ck] }; }
            }
            fitAgg.floorMaxDepth = Math.max(fitAgg.floorMaxDepth, Number(fm.floorMaxDepth) || 0);
            if (fm.floorMinGap != null) fitAgg.floorMinGap = Math.min(fitAgg.floorMinGap, Number(fm.floorMinGap) || 0);
            if (fm.seatGap != null) {
              fitAgg.seatGapMin = Math.min(fitAgg.seatGapMin, fm.seatGap); fitAgg.seatGapMax = Math.max(fitAgg.seatGapMax, fm.seatGap);
              if (Math.abs(fm.seatGap) > fitAgg.seatGapAbs) { fitAgg.seatGapAbs = Math.abs(fm.seatGap); fitAgg.seatGapWorst = fm.seatGap; }
            }
            if (fm.seatGapActual != null) {
              fitAgg.seatGapActualMin = Math.min(fitAgg.seatGapActualMin, fm.seatGapActual); fitAgg.seatGapActualMax = Math.max(fitAgg.seatGapActualMax, fm.seatGapActual);
              if (Math.abs(fm.seatGapActual) > fitAgg.seatGapActualAbs) { fitAgg.seatGapActualAbs = Math.abs(fm.seatGapActual); fitAgg.seatGapActualWorst = fm.seatGapActual; fitAgg.seatActualTop = fm.seatActualTop; }
            }
          }
        } else if (scene === 'bathroom') {
          var bm = this.getBathFitMetrics ? this.getBathFitMetrics('primary') : null;
          if (bm) {
            if (!bathAgg) bathAgg = { maxWall: 0, wallHits: 0, floorDepth: 0, outsideBelowRim: 0, farOutsideBelowRim: 0, rimContact: 0, slot: bm.slot, anchor: bm.anchor, furniture: {}, furnitureMax: 0 };
            if ((bm.wallHits || 0) > 0) { bathAgg.wallHits = Math.max(bathAgg.wallHits, bm.wallHits); if ((bm.maxWall || 0) > bathAgg.maxWall) { bathAgg.maxWall = bm.maxWall; bathAgg.worstWall = bm.worstWall; } }
            bathAgg.floorDepth = Math.max(bathAgg.floorDepth, Number(bm.floorDepth) || 0);
            bathAgg.outsideBelowRim = Math.max(bathAgg.outsideBelowRim, bm.outsideBelowRim || 0);
            bathAgg.farOutsideBelowRim = Math.max(bathAgg.farOutsideBelowRim, bm.farOutsideBelowRim || 0);
            bathAgg.rimContact = Math.max(bathAgg.rimContact, bm.rimContact || 0);
            for (var ofk in (bm.furnitureHits || {})) {
              var ofv = bm.furnitureHits[ofk];
              if (!bathAgg.furniture[ofk] || (ofv.depth || 0) > (bathAgg.furniture[ofk].depth || 0)) bathAgg.furniture[ofk] = ofv;
            }
            bathAgg.furnitureMax = Math.max(bathAgg.furnitureMax || 0, bm.furnitureMax || 0);
            if (bm.furnitureMax && bm.furnitureMax >= (bathAgg.furnitureMax || 0)) bathAgg.worstFurniture = bm.worstFurniture;
          }
        }
        var m = this._furniturePenetration(scene);
        if (!m) continue;
        if (m.body && (!bodyMax || m.body.depth > bodyMax.depth)) { bodyMax = m.body; worstAt = frac; }
        if (m.legs && (!legsMax || m.legs.depth > legsMax.depth)) legsMax = m.legs;
        if (m.floor && (!floorMax || m.floor.depth > floorMax.depth)) floorMax = m.floor;
        var an = this._debugBodyAnalysis ? this._debugBodyAnalysis() : null;
        if (an) {
          if (an.buttMinY != null) { contact.maxButt = Math.max(contact.maxButt, an.buttMinY); contact.minButt = Math.min(contact.minButt, an.buttMinY); }
          if (an.feetMinY != null) { contact.maxFeet = Math.max(contact.maxFeet, an.feetMinY); contact.minFeet = Math.min(contact.minFeet, an.feetMinY); }
          if (an.torsoMinY != null) { contact.maxTorso = Math.max(contact.maxTorso, an.torsoMinY); contact.minTorso = Math.min(contact.minTorso, an.torsoMinY); }
          if (an.lowerMin != null) contact.maxLow = Math.max(contact.maxLow, an.lowerMin);
        }
        if (Math.abs(frac - 0.5) < 0.11 && !midBones) {
          var mm = this.getPoseMetrics();
          midBones = mm ? { pelvis: mm.pelvis, footL: mm.footL, footR: mm.footR, head: mm.head } : null;
        }
      }
      ['maxButt','minButt','maxFeet','minFeet','maxTorso','minTorso','maxLow'].forEach(function (k) { if (!isFinite(contact[k])) contact[k] = null; else contact[k] = Math.round(contact[k] * 1000) / 1000; });
      if (fitAgg) {
        ['floorMaxDepth','floorMinGap','seatGapMin','seatGapMax','seatGapAbs','seatGapActualMin','seatGapActualMax','seatGapActualAbs'].forEach(function (k) {
          if (fitAgg[k] != null && !isFinite(fitAgg[k])) fitAgg[k] = null; else if (fitAgg[k] != null) fitAgg[k] = Math.round(fitAgg[k] * 1000) / 1000;
        });

      }
      out.push({ clip: name, pose: homePose(this, name), dur: Math.round(dur * 1000) / 1000,
        body: bodyMax, legs: legsMax, floor: floorMax, worstAt: worstAt, mid: midBones, contact: contact,
        fit: fitAgg, bath: bathAgg, gdbg: this._lastGroundDebug || null });
    }
    this._restoreLegFold();
    this.mixer.stopAllAction();
    this.action = null; this.prevAction = null; this.currentClip = ''; this._playingPose = '';
    this._homeActive = false;
    if (prevScene && this.sceneGroups[prevScene]) this.setScene(prevScene);
    if (prevClip && this.clipMap[prevClip] && this.mixer) {
      this._play(prevClip, 0, 0.016, true);
      if (this.action) { this.action.time = Math.max(0, prevTime || 0); this.mixer.update(0); }
      this._groundPose();
    }
    this._debugNoSmooth = false;
    this._aptScanLocal = false;
    return out;
  };
  Avatar3DClient.prototype.getPoseMetrics = function () {
    if (!this.root || !this.bodyMesh || !this.bodyMesh.skeleton || !this.groundIndices || !this.bones) return null;
    var T = root.THREE, v = this._metricsVec || (this._metricsVec = new T.Vector3());
    var body = this.bodyMesh, idx = this.groundIndices;
    var minY = Infinity, maxY = -Infinity, minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (var i = 0; i < idx.length; i++) {
      body.boneTransform(idx[i], v); v.applyMatrix4(body.matrixWorld);
      if (v.y < minY) minY = v.y; if (v.y > maxY) maxY = v.y;
      if (v.x < minX) minX = v.x; if (v.x > maxX) maxX = v.x;
      if (v.z < minZ) minZ = v.z; if (v.z > maxZ) maxZ = v.z;
    }
    var seatContact = Infinity, sIdx = this.seatIndices && this.seatIndices.length ? this.seatIndices : idx;
    var pos = body.geometry.attributes.position;
    for (var j = 0; j < sIdx.length; j++) {
      var vi = sIdx[j], ry = pos.getY(vi);
      if (ry < 0.78 || ry > 1.12) continue;
      body.boneTransform(vi, v); v.applyMatrix4(body.matrixWorld);
      if (v.y < seatContact) seatContact = v.y;
    }
    var p = this.bones['b__Pelvis__'], h = this.bones['b__Head__'];
    var lf = this.bones['b__L_Foot__'], rf = this.bones['b__R_Foot__'];
    var pv = new T.Vector3(), hv = new T.Vector3(), fv = new T.Vector3();
    if (p) p.getWorldPosition(pv); if (h) h.getWorldPosition(hv);
    var feetY = null;
    if (lf && rf) { lf.getWorldPosition(fv); var ly = fv.y; rf.getWorldPosition(fv); feetY = (ly + fv.y) / 2; }
    function bp(name) {
      var b = this.bones[name]; if (!b) return null;
      var o = new T.Vector3(); b.getWorldPosition(o); return [o.x, o.y, o.z];
    }
    return {
      clip: this.currentClip, scene: this.sceneName, pose: homePose(this, this.currentClip),
      minY: minY, maxY: maxY, minX: minX, maxX: maxX, minZ: minZ, maxZ: maxZ,
      seatContactY: isFinite(seatContact) ? seatContact : null,
      pelvis: p ? [pv.x, pv.y, pv.z] : null, head: h ? [hv.x, hv.y, hv.z] : null, feetY: feetY,
      footL: bp.call(this, 'b__L_Foot__'), footR: bp.call(this, 'b__R_Foot__'),
      calfL: bp.call(this, 'b__L_Calf__'), calfR: bp.call(this, 'b__R_Calf__'),
      handL: bp.call(this, 'b__L_Hand__'), handR: bp.call(this, 'b__R_Hand__'),
      root: [this.root.position.x, this.root.position.y, this.root.position.z],
      yaw: this.root.rotation.y
    };
  };
  // The Blender exports contain three alternative axilla-hair density/colour
  // meshes sharing the same UV islands.  glTF splits them into three SkinnedMesh
  // primitives with _1/_2/_3 suffixes; rendering all three stacked produced
  // visible overlaid hair/texture artefacts (especially on Jannik).  Keep the
  // medium layer only for every avatar and every outfit.
  Avatar3DClient.prototype._pruneOverlayMeshes = function (root) {
    var groups = {};
    root.traverse(function (o) {
      if (!o.isMesh) return;
      var m = /^(.*AxillaHair.*?)(?:_(\d+))?$/.exec(o.name || '');
      if (!m) return;
      var key = m[1];
      var idx = m[2] ? parseInt(m[2], 10) : 1;
      (groups[key] || (groups[key] = [])).push({ mesh: o, idx: idx });
    });
    var self = this;
    Object.keys(groups).forEach(function (key) {
      var list = groups[key];
      list.sort(function (a, b) { return a.idx - b.idx; });
      var keep = list.filter(function (x) { return x.idx === 2; })[0] || list[Math.min(1, list.length - 1)];
      list.forEach(function (x) {
        if (x === keep) return;
        x.mesh.visible = false;
        x.mesh.frustumCulled = false;
        // Remove from the render graph; geometry/material disposal is handled
        // together with the whole actor root when it is replaced.
        if (x.mesh.parent) x.mesh.parent.remove(x.mesh);
        self._overlayPruned = (self._overlayPruned || 0) + 1;
      });
    });
    return groups;
  };
  Avatar3DClient.prototype._install = function (gltf, avatar, outfit, sameAvatar) {
    var T = root.THREE, self = this;
    var oldClip = (sameAvatar && this.loadedAvatar === avatar) ? this.currentClip : '';
    var oldTime = (oldClip && this.action) ? this.action.time : 0;
    if (this.root) { this._disposeRoot(this.root); this.root = null; }
    this.bones = {}; this.rest = {}; this.restPos = {};
    this.root = gltf.scene || gltf.scenes[0];
    this._pruneOverlayMeshes(this.root);
    this.loadedAvatar = ''; this.loadedOutfit = outfit;
    this.root.traverse(function (o) {
      if (o.isMesh) {
        o.frustumCulled = false;
        var mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(function (m) {
          if (!m) return;
          m.side = T.FrontSide;
          if (m.map) {
            m.transparent = false; m.alphaTest = 0.4; m.depthWrite = true;
            // Keep the 2048x4096 skin atlases on a trilinear mip chain and use
            // modest anisotropic filtering so fine body hair stays stable at
            // glancing leg/arm angles on desktop and iOS Safari.
            var mapChanged = false;
            var maxAniso = (self.renderer && self.renderer.capabilities && self.renderer.capabilities.getMaxAnisotropy)
              ? self.renderer.capabilities.getMaxAnisotropy() : 1;
            var aniso = Math.min(4, Math.max(1, Number(maxAniso) || 1));
            if (m.map.anisotropy !== aniso) { m.map.anisotropy = aniso; mapChanged = true; }
            if (T.LinearMipmapLinearFilter !== undefined && m.map.minFilter !== T.LinearMipmapLinearFilter) {
              m.map.minFilter = T.LinearMipmapLinearFilter; mapChanged = true;
            }
            if (T.LinearFilter !== undefined && m.map.magFilter !== T.LinearFilter) {
              m.map.magFilter = T.LinearFilter; mapChanged = true;
            }
            if (m.map.generateMipmaps !== true) { m.map.generateMipmaps = true; mapChanged = true; }
            if (mapChanged) m.map.needsUpdate = true;
          }
          // Legacy Sims atlases carry a dark specular map; glTF maps it to a
          // roughness texture whose near-zero values turn skin into mirror-gloss
          // plastic under the studio lights. Use a matte, non-metallic response
          // for the single skin/outfit material instead of the legacy map.
          if (m.roughnessMap) m.roughnessMap = null;
          if (m.metalnessMap) m.metalnessMap = null;
          if (m.aoMap && !m.map) m.aoMap = null;
          if (m.roughness !== undefined) m.roughness = 0.8;
          if (m.metalness !== undefined) m.metalness = 0;
          if (m.envMapIntensity !== undefined) m.envMapIntensity = 0.3;
          if (m.specularIntensity !== undefined) m.specularIntensity = 0.3;
          m.needsUpdate = true;
        });
      }
      if (o.isBone || (o.name && o.name.indexOf('b__') === 0)) {
        self.bones[o.name] = o;
        self.rest[o.name] = o.quaternion.clone();
        self.restPos[o.name] = o.position.clone();
      }
    });
    this._restWorld = {};
    var restWorld = function (name) {
      if (self._restWorld[name]) return self._restWorld[name];
      var q = self.rest[name];
      if (!q) return null;
      var out = q.clone();
      var bone = self.bones[name];
      var pname = bone && bone.parent ? bone.parent.name : '';
      if (pname && self.rest[pname]) {
        var pq = restWorld(pname);
        if (pq) out.premultiply(pq);
      }
      self._restWorld[name] = out;
      return out;
    };
    Object.keys(this.rest).forEach(restWorld);
    this.armTargets = [];
    this._armA = new T.Vector3(); this._armB = new T.Vector3(); this._armC = new T.Vector3();
    this.root.traverse(function (o) {
      if (!o.isSkinnedMesh || !o.morphTargetDictionary) return;
      ['L', 'R'].forEach(function (side) {
        var index = o.morphTargetDictionary['ArmFlex_' + side];
        var prefix = 'b__' + side + '_';
        var shoulder = self.bones[prefix + 'UpperArm__'];
        var elbow = self.bones[prefix + 'Forearm__'];
        var wrist = self.bones[prefix + 'Hand__'];
        if (index != null && shoulder && elbow && wrist) {
          self.armTargets.push({index:index, values:o.morphTargetInfluences,
            shoulder:shoulder, elbow:elbow, wrist:wrist});
        }
      });
    });
    this.scene.add(this.root);
    this._captureRootFrames();
    // Skeleton retargeting: all seven avatars share bone names but some use different
    // rest orientations/proportions; remap baked Jannik tracks to this avatar's rig.
    var needPrep = !this._retarget || this._retarget.avatar !== avatar;
    if (needPrep) this._prepareRetarget(avatar);
    this._rebuildClipMap();
    this.loadedAvatar = avatar;
    this._seatFoldCache = {}; this._sofaFoldCache = {}; this._furnitureFoldCache = {}; this._furnitureIdx = null; this._furnitureIdxBody = null;
    this._prepareGround();
    this._applyFit();
    this.mixer = new T.AnimationMixer(this.root);
    this.currentClip = ''; this.action = null; this.prevAction = null; this._lastDirectorAction = null;
    if (oldClip && this.clipMap[oldClip]) {
      this._play(oldClip, oldTime, 0.016);
      if (this.action && oldTime > 0) this.action.time = oldTime % Math.max(0.01, this.action.getClip().duration);
    }
    this._groundPose();
    this._frame();
    if (this.options.visible) this.options.visible(true);
  };
  Avatar3DClient.prototype._frame = function () {
    if (!this.camera || !this.root) return;
    if (this._syncCanvasSize) this._syncCanvasSize(false);
    var box = new root.THREE.Box3().setFromObject(this.root);
    var h = Math.max(0.5, box.max.y - box.min.y), cy = (box.max.y + box.min.y) / 2;
    if (this.showerOn) { h = Math.max(h, 2.25); cy = 1.12; }
    var w = this.canvas ? this.canvas.width : 384, hh = this.canvas ? this.canvas.height : 512;
    var aspect = Math.max(0.2, w / Math.max(1, hh));
    this.camera.aspect = aspect; this.camera.updateProjectionMatrix();
    if (this.view === 'portrait') {
      var top = box.max.y - 0.02;
      this.camera.fov = 24;
      this.camera.position.set(0, top - 0.14, 0.95);
      this.camera.lookAt(0, top - 0.14, 0);
    } else {
      this._camBaseY = this.showerOn ? 1.14 : 0.96;
      var floor = this._groundY();
      var ffx = Number(this._viewFocusX) || 0, ffz = Number(this._viewFocusZ) || 0;
      var flift = Number(this._viewCamLift) || 0, fyaw = Number(this._viewCamYaw) || 0;
      var stand = this.showerOn
        ? { minX: ffx - 0.56, maxX: ffx + 0.56, minY: floor, maxY: 2.30, minZ: ffz - 0.56, maxZ: ffz + 0.56 }
        : { minX: ffx - 0.34, maxX: ffx + 0.34, minY: floor, maxY: 1.93, minZ: ffz - 0.24, maxZ: ffz + 0.34 };
      this._camMinDist = this._requiredCameraDist(stand, 0.90, 0.88);
      this._camDist = this._camMinDist;
      this.camera.fov = 32;
      var felev = Number(this._viewCamElev) || 0;
      if (felev > 0.001) {
        var ffy = this._viewFocusY != null ? Number(this._viewFocusY) : (floor + 0.62);
        var fhd = Math.cos(felev) * this._camDist;
        this.camera.position.set(ffx + Math.sin(fyaw) * fhd, ffy + Math.sin(felev) * this._camDist,
          ffz + Math.cos(fyaw) * fhd);
        this.camera.lookAt(ffx, ffy, ffz);
      } else {
        this.camera.position.set(ffx + Math.sin(fyaw) * this._camDist, this._camBaseY + 0.06 + flift,
          ffz + Math.cos(fyaw) * this._camDist);
        this.camera.lookAt(ffx, this._camBaseY + flift * 0.25, ffz);
      }
    }
    this.camera.updateProjectionMatrix();
    if (this.virtualCylinder) this._applyOrbit();
  };
  Avatar3DClient.prototype._play = function (name, time, dt, forceRestart) {
    var T = root.THREE;
    if (!this.mixer) return;
    var pose = homePose(this, name);
    var requested = this.clipMap[name];
    if (!requested) {
      // Never silently play stand or another animation when the mapped clip is absent.
      this.missingClip = name;
      this.lastClipError = 'Animation fehlt: ' + name;
      this._err(new Error(this.lastClipError));
      return;
    }
    this.missingClip = '';
    this.lastClipError = '';
    // Always play the requested, catalogued clip. Scene home poses only position/orient
    // the avatar; they never silently substitute another animation.
    var clip = requested;
    if (name !== this.currentClip || pose !== this._playingPose || forceRestart) {
      if ((pose || this._playingPose) && pose !== this._playingPose) {
        // Living Mode blends across pose families instead of cutting hard; manual
        // jumps keep the shorter crossfade and reset stale actions.
        if (!this.living) {
          this.mixer.stopAllAction();
          this.prevAction = this.action = null;
        }
      }
      this._playingPose = pose;
      if (this.action) this.prevAction = this.action;
      var act = this.mixer.clipAction(clip);
      act.reset();
      act.setLoop(T.LoopRepeat, Infinity);
      act.enabled = true;
      act.setEffectiveWeight(1);
      if (this.prevAction && this.prevAction !== act) {
        act.crossFadeFrom(this.prevAction, this.living ? 0.70 : 0.32, false);
      }
      act.play();
      this.action = act; this.currentClip = name;
      // Keep the playback phase across outfit/model reloads and synchronized pairs.
      if (clip.duration > 0) this.action.time = Math.abs(Number(time) || 0) % clip.duration;
    } else if (forceRestart && this.action && clip.duration > 0) {
      this.action.time = Math.abs(Number(time) || 0) % clip.duration;
    }
  };
  Avatar3DClient.prototype.setLiving = function (active, opts) {
    this.living = !!active;
    this.livingOpts = opts || {};
    if (!this.living) this.livingOpts = {};
  };
  Avatar3DClient.prototype._restAxisInParent = function (name, axis) {
    var T = root.THREE, b = this.bones && this.bones[name];
    var parentName = b && b.parent ? b.parent.name : '';
    var pq = parentName && this._restWorld ? this._restWorld[parentName] : null;
    var out = axis.clone();
    if (pq) out.applyQuaternion(pq.clone().conjugate());
    return out;
  };
  Avatar3DClient.prototype._restGlobalDeltaInParent = function (name, globalQ) {
    var T = root.THREE, b = this.bones && this.bones[name];
    var parentName = b && b.parent ? b.parent.name : '';
    var pq = parentName && this._restWorld ? this._restWorld[parentName] : null;
    if (!pq) return globalQ.clone();
    return pq.clone().conjugate().multiply(globalQ).multiply(pq);
  };
  Avatar3DClient.prototype._resetFaceForMixer = function () {
    var names = ['b__Jaw__', 'b__L_Eye__', 'b__R_Eye__', 'b__L_UpLid__', 'b__R_UpLid__', 'b__L_LoLid__', 'b__R_LoLid__',
      'b__L_InBrow__', 'b__L_MidBrow__', 'b__L_OutBrow__', 'b__R_InBrow__', 'b__R_MidBrow__', 'b__R_OutBrow__',
      'b__L_Mouth__', 'b__R_Mouth__', 'b__L_UpLip__', 'b__R_UpLip__', 'b__UpLip__', 'b__LoLip__', 'b__L_LoLip__', 'b__R_LoLip__',
      'b__Head__', 'b__Neck__'];
    for (var i = 0; i < names.length; i++) {
      var n = names[i], bone = this.bones && this.bones[n], q = this.rest && this.rest[n];
      if (bone && q) bone.quaternion.copy(q);
    }
  };
  Avatar3DClient.prototype._applyFace = function (mouth, clock, dt) {
    var T = root.THREE, b = this.bones, r = this.rest;
    if (!b || !r) return;
    var t = clock || 0;
    var openAmt = Math.max(0, Math.min(1, ((mouth && mouth[0]) || 0) / 10));
    var talking = !!(mouth && (Math.abs(mouth[0]) > 0.02 || Math.abs(mouth[1]) > 0.02 || Math.abs(mouth[2]) > 0.02));
    var jaw = b['b__Jaw__'];
    if (jaw && r['b__Jaw__'] && talking) {
      var open = Math.max(0, Math.min(14, (mouth && mouth[0]) || 0)) / 14;
      // Pure hinge around the anatomical lateral axis: never sideways. Applied
      // additively on the mixer pose in parent space so clip motion stays intact.
      var hinge = this._restAxisInParent('b__Jaw__', new T.Vector3(1, 0, 0));
      jaw.quaternion.premultiply(new T.Quaternion().setFromAxisAngle(hinge, -open * 0.25));
    }
    // Gaze: follow pointer slightly plus micro-saccades; additive on animated pose.
    var px = (this.pointer && this.pointer.x) || 0, py = (this.pointer && this.pointer.y) || 0;
    var gx = px * 0.075 + Math.sin(t * 0.37) * 0.035 + Math.sin(t * 1.27) * 0.012;
    var gy = py * 0.05 + Math.sin(t * 0.29 + 1.1) * 0.022;
    var partnerGaze = this._partnerGaze ? this._partnerGaze(false) : null;
    if (partnerGaze) { gx += partnerGaze.yaw * 0.42; gy += partnerGaze.pitch * 0.42; }
    var propGaze = this._propGaze && this._propGaze.primary;
    if (propGaze) { gx += propGaze.yaw * 0.50; gy += propGaze.pitch * 0.45; }
    if (this.living) {
      // Living Mode: autonomous gaze drift and micro-saccades while nobody points at the canvas.
      gx += Math.sin(t * 0.19 + 0.7) * 0.05 + Math.sin(t * 0.83) * 0.018;
      gy += Math.sin(t * 0.23 + 1.9) * 0.024;
    }
    ['b__L_Eye__', 'b__R_Eye__'].forEach(function (n) {
      if (b[n] && r[n]) {
        var ex = this._restAxisInParent(n, new T.Vector3(1, 0, 0));
        var ey = this._restAxisInParent(n, new T.Vector3(0, 0, 1));
        var dq = new T.Quaternion().setFromAxisAngle(ey, gx).multiply(new T.Quaternion().setFromAxisAngle(ex, gy));
        b[n].quaternion.premultiply(dq);
      }
    }, this);
    // Brows lift with speech and soften on calm/sweet.
    var browAmt = 0.035 + openAmt * 0.11;
    ['b__L_InBrow__', 'b__L_MidBrow__', 'b__L_OutBrow__', 'b__R_InBrow__', 'b__R_MidBrow__', 'b__R_OutBrow__'].forEach(function (n) {
      if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -browAmt));
    });
    var w = (mouth && mouth[1]) || 0, rd = (mouth && mouth[2]) || 0;
    if (talking) {
      ['b__L_Mouth__', 'b__R_Mouth__'].forEach(function (n, i) {
        if (b[n] && r[n]) {
          var sign = i === 0 ? 1 : -1;
          b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 1, 0), sign * (w * 0.11 - rd * 0.075)));
        }
      });
      ['b__L_UpLip__', 'b__R_UpLip__'].forEach(function (n) {
        if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), openAmt * (0.035 + rd * 0.03)));
      });
      ['b__L_LoLip__', 'b__R_LoLip__'].forEach(function (n) {
        if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -openAmt * (0.03 + w * 0.025)));
      });
    }
    // Natural irregular blink schedule (2.2–5.4 s, occasional double blink).
    var step = (typeof dt === 'number' && dt > 0) ? dt : 0.016;
    this._blinkT += step;
    if (this._blinkT >= this._blinkNext) {
      this._blinkT = 0;
      this._blinkNext = this._doubleBlink ? 5.7 : (2.2 + Math.random() * 3.2);
      this._doubleBlink = !this._doubleBlink;
    }
    var bp = this._blinkT / 0.16;
    var blink = bp < 1 ? Math.sin(Math.PI * Math.min(1, bp)) : 0;
    if (this._doubleBlink && bp >= 1.05 && bp < 1.75) blink = Math.sin(Math.PI * Math.min(1, (bp - 1.05) / 0.7));
    var bl = this.currentClip === 'sleep' && homePose(this, 'sleep') ? 1 : Math.max(0, Math.min(1, blink));
    ['b__L_UpLid__', 'b__R_UpLid__'].forEach(function (n) {
      if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), bl * 0.38));
    });
    ['b__L_LoLid__', 'b__R_LoLid__'].forEach(function (n) {
      if (b[n] && r[n]) b[n].quaternion.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), -bl * 0.09));
    });
    // Subtle head/neck follow + breathing nod, additive on the current animation.
    var headYaw = px * 0.12 + Math.sin(t * 0.31) * 0.018;
    var headPitch = -py * 0.075 + Math.sin(t * 0.24) * 0.012 + openAmt * 0.01;
    if (partnerGaze) { headYaw += partnerGaze.yaw; headPitch += partnerGaze.pitch; }
    if (propGaze) { headYaw += propGaze.yaw * 0.65; headPitch += propGaze.pitch * 0.65; }
    var headRoll = Math.sin(t * 0.17) * 0.015;
    if (this._duoSpeaking === 'companion' && !openAmt) {
      var lnod = Math.max(0, Math.sin(t * 2.2 + 0.6));
      headPitch += lnod * lnod * 0.024;
      headRoll += Math.sin(t * 1.05 + 0.2) * 0.010;
    }
    var duoGest = this._duoGestureOffset ? this._duoGestureOffset(false) : null;
    if (duoGest) { headYaw += duoGest.headYaw; headPitch += duoGest.headPitch; headRoll += duoGest.headRoll; gx += duoGest.headYaw * 0.35; gy += duoGest.headPitch * 0.35; }
    if (this.living) {
      var lphase = (this.livingOpts && this.livingOpts.phase) || 'leisure';
      var energy = Math.max(0.2, Math.min(1, Number(this.livingOpts && this.livingOpts.energy) || 0.6));
      headYaw += Math.sin(t * 0.16 + 1.3) * (0.035 + energy * 0.025);
      headPitch += Math.sin(t * 0.21 + 0.4) * 0.022;
      headRoll += Math.sin(t * 0.13 + 2.1) * 0.028;
      if (lphase === 'music') {
        var bpm = Math.max(60, Math.min(180, Number(this.livingOpts && this.livingOpts.bpm) || 104));
        var beatPhase = t * (bpm / 60) * Math.PI;
        headPitch += Math.sin(beatPhase) * 0.035 * energy;
        headRoll += Math.sin(beatPhase * 0.5) * 0.03 * energy;
      } else if (lphase === 'sleep') {
        headPitch += 0.05;
      }
    }
    var hq = new T.Quaternion().setFromEuler(new T.Euler(headPitch, headYaw, headRoll, 'YXZ'));
    if (b['b__Head__'] && r['b__Head__']) {
      b['b__Head__'].quaternion.premultiply(this._restGlobalDeltaInParent('b__Head__', hq));
    }
    if (b['b__Neck__'] && r['b__Neck__']) {
      var nq = new T.Quaternion().setFromEuler(new T.Euler(headPitch * 0.34, headYaw * 0.34, headRoll * 0.34, 'YXZ'));
      b['b__Neck__'].quaternion.premultiply(this._restGlobalDeltaInParent('b__Neck__', nq));
    }
  };
  Avatar3DClient.prototype._loop = function () {
    var self = this;
    function tick() {
      if (!self.active) { self.raf = 0; return; }
      self.raf = requestAnimationFrame(tick);
      if (self._debugPaused) return;
      if (self._glLost) return;
      self._sync();
      if (!self.renderer || !self.root) return;
      if (self._syncCanvasSize(false) && self._frame) self._frame();
      var now = self.options.clock ? self.options.clock() : performance.now() / 1000;
      if (self.epoch === undefined) self.epoch = now;
      if (!self.anims && !self.animPromise) {
        var animNow = (typeof performance !== 'undefined' ? performance.now() : Date.now());
        if (!self._animsRetryAt || animNow >= self._animsRetryAt) {
          self._animsRetryAt = animNow + 2500;
          self._loadAnims().then(function () {
            if (self.anims && self.loadedAvatar) {
              self._rebuildClipMap();
              if (!self.currentClip) self._play('stand', 0, 0.016);
            }
          });
        }
      } else if (self.anims && self._packsFailed && !self._animsPacksPromise) {
        var packNow = (typeof performance !== 'undefined' ? performance.now() : Date.now());
        var retryPack = false;
        Object.keys(self._packsFailed).forEach(function (url) {
          if (!self._packsFailed[url] || packNow >= self._packsFailed[url]) { delete self._packsFailed[url]; retryPack = true; }
        });
        if (retryPack) self._loadAnimsPacks();
      }
      var state = self.options.state ? self.options.state() : { phase: 'idle', recording: false };
      var playing = self.segments.some(function (s) { return now >= s.start && now < s.start + s.duration; });
      var phase = playing ? 'speaking' : (state.phase === 'speaking' ? 'thinking' : state.phase);
      var mouth = root.JannikMouthAt ? root.JannikMouthAt(self.segments, now) : [0, 0, 0];
      var frame = self.director.frame(now - self.epoch, phase, mouth, state.recording);
      var dt = self.lastT ? Math.min(0.1, Math.max(0.001, now - self.lastT)) : 0.016;
      self.lastT = now;
      var motion = frame.clip;
      if (self.sceneName === 'sofa' && !self.showerOn && !self.director.action &&
          /^(stand|weight_shift|relaxed|talk|listen|think)$/.test(motion)) motion = 'seated';
      var nextActionObj = self.director ? self.director.action : null;
      var forceRestart = !!(nextActionObj && nextActionObj !== self._lastDirectorAction);
      self._lastDirectorAction = nextActionObj;
      self._play(motion, frame.time, dt, forceRestart);
      if (self.mixer) { self._resetFaceForMixer(); self.mixer.update(dt); }
      // Shared pair clock: wall-clock phase keeps both actors aligned even if a
      // model load or low frame rate temporarily stretches the frame dt.
      if (self._pairSync && self._pairSync.startedAt != null && self.action && self.director && self.director.action &&
          self.director.action.pairId && self.director.action.pairId === self._pairSync.pairId) {
        var pairDur = self.action.getClip ? self.action.getClip().duration : 0;
        if (pairDur > 0) self.action.time = Math.max(0, now - self._pairSync.startedAt) % pairDur;
      } else if (self._pairSync && (!self.director || !self.director.action)) {
        self._pairSync = null;
      }
      self._applyFace(mouth, now - self.epoch, dt);
      self._groundPose();
      if (self._updateActorProp) self._updateActorProp('primary', self.currentClip,
        (self.director && self.director.action && self.director.action.id) || '', { now: now, dt: dt });
      if (self._stepCompanion) self._stepCompanion(now, dt);
      if (self._stepResidentActors) self._stepResidentActors(now, dt);
      if (self.showerOn) self._showerStep(dt);
      self._sceneStep(dt);
      if (self.virtualCylinder) self._applyOrbit();
      self._autoStep(now - self.epoch, phase);
      // Camera-side fill guarantees the face/front is well lit in every camera
      // mode, room and day/night phase without changing the room atmosphere.
      if (self.avatarFill && self.camera) self.avatarFill.position.copy(self.camera.position);
      try {
        self.renderer.render(self.scene, self.camera);
      } catch (renderErr) {
        try {
          if (self.renderer.getContext && self.renderer.getContext().isContextLost && self.renderer.getContext().isContextLost()) {
            self._glLost = true; return;
          }
        } catch (e2) {}
        throw renderErr;
      }
      self.frames++;
      if (!self.fpsSince) self.fpsSince = performance.now();
      var elapsedFps = performance.now() - self.fpsSince;
      if (elapsedFps >= 1000) {
        self.fps = Math.round(self.frames * 1000 / elapsedFps);
        if (self.canvas) self.canvas.dataset.fps = String(self.fps);
        if (self.fpsEl) { self.fpsEl.hidden = false; self.fpsEl.textContent = self.fps + ' FPS'; }
        self.frames = 0; self.fpsSince = performance.now();
        self._adaptQuality(now);
      }
    }
    this.raf = requestAnimationFrame(tick);
  };
  Avatar3DClient.prototype._adaptQuality = function (now) {
    if (!this.renderer || !this.fps) return;
    if (now - this._qualityChecked < 4) return;
    this._qualityChecked = now;
    // Monotonic, hysteretic resolution scaling: only lower after two
    // consecutive very-low-FPS windows (with a long cooldown) and never
    // auto-raise again while the session runs.  The old 25/48 FPS ping-pong
    // re-allocated the drawing buffer every 3 s and visibly pulsed the scene.
    if (this.fps < 24) this._qualityLowStreak = (this._qualityLowStreak || 0) + 1;
    else this._qualityLowStreak = 0;
    if (this._qualityLowStreak >= 2 && this._pixelRatio > 0.85 && now - (this._qualityLastDown || 0) > 10) {
      this._pixelRatio = Math.max(0.85, this._pixelRatio - 0.15);
      this._qualityLastDown = now;
      this._qualityLowStreak = 0;
      this._syncCanvasSize(true);
    }
  };

  Avatar3DClient.prototype._buildShower = function () {
    var T = root.THREE, g = new T.Group(); g.visible = false;
    var SX = -0.88, SZ = 0.46;
    g.position.set(SX, 0, SZ);
    var seg = (this._propLow) ? 28 : 40;
    var glassMat = new T.MeshPhysicalMaterial({ color: 0xcfeaff, transparent: true, opacity: .11, roughness: .03, metalness: 0, clearcoat: 1, clearcoatRoughness: .05, side: T.DoubleSide, depthWrite: false });
    var glass = new T.Mesh(new T.CylinderGeometry(.60, .60, 2.2, seg, 1, true), glassMat);
    glass.position.y = 1.10; g.add(glass);
    var chrome = new T.MeshStandardMaterial({ color: new T.Color(0xcbd5dc).convertSRGBToLinear(), metalness: .92, roughness: .2 });
    var trayMat = new T.MeshStandardMaterial({ color: new T.Color(0x20272e).convertSRGBToLinear(), roughness: .32, metalness: .15 });
    var tray = new T.Mesh(new T.CylinderGeometry(.62, .64, .07, seg), trayMat);
    tray.position.y = .035; g.add(tray);
    var trayRim = new T.Mesh(new T.TorusGeometry(.615, .016, 6, seg), chrome); trayRim.rotation.x = Math.PI / 2; trayRim.position.y = .068; g.add(trayRim);
    [0.08, 2.16].forEach(function (y) { var ring = new T.Mesh(new T.TorusGeometry(.605, .014, 6, seg), chrome); ring.rotation.x = Math.PI / 2; ring.position.y = y; g.add(ring); });
    var pipe = new T.Mesh(new T.CylinderGeometry(.017, .017, .92, 12), chrome); pipe.position.set(0, 1.94, -.36); g.add(pipe);
    // curved arm to the rainfall head above the avatar
    var arm = new T.Mesh(new T.CylinderGeometry(.013, .013, .30, 10), chrome); arm.rotation.x = Math.PI / 2; arm.position.set(0, 2.02, -.22); g.add(arm);
    var head = new T.Mesh(new T.CylinderGeometry(.115, .135, .038, 24), chrome); head.position.set(0, 1.99, -.09); head.rotation.x = -.16; g.add(head);
    head.name = 'ShowerHead';
    var mixer = new T.Mesh(new T.BoxGeometry(.095, .14, .05), chrome); mixer.position.set(0, 1.08, -.56); g.add(mixer);
    [-.036, .036].forEach(function (dx) { var kn = new T.Mesh(new T.CylinderGeometry(.027, .028, .03, 12), chrome); kn.rotation.x = Math.PI / 2; kn.position.set(dx, 1.08, -.52); g.add(kn); });
    // handheld shower on rail + hose loop
    var rail = new T.Mesh(new T.CylinderGeometry(.010, .010, .72, 10), chrome); rail.position.set(-.34, 1.40, -.50); g.add(rail);
    var handset = new T.Mesh(new T.CylinderGeometry(.026, .017, .13, 12), chrome); handset.position.set(-.25, 1.46, -.41); handset.rotation.z = -.3; g.add(handset);
    // Water particles live in shower-group space; their emitter origin/direction are
    // derived from the actual head world matrix every step (_showerEmitterLocal).
    var dropTex = null;
    try {
      var dc = document.createElement('canvas'); dc.width = dc.height = 32; var dctx = dc.getContext('2d');
      var dg = dctx.createRadialGradient(16, 16, 0, 16, 16, 16);
      dg.addColorStop(0, 'rgba(255,255,255,0.95)'); dg.addColorStop(0.45, 'rgba(220,244,255,0.65)'); dg.addColorStop(1, 'rgba(190,230,255,0)');
      dctx.fillStyle = dg; dctx.fillRect(0, 0, 32, 32);
      dropTex = new T.CanvasTexture(dc);
    } catch (e) { dropTex = null; }
    function makeWater(count, size, opacity, speed, spread) {
      var geo = new T.BufferGeometry(); var pos = new Float32Array(count * 3);
      geo.setAttribute('position', new T.BufferAttribute(pos, 3));
      var wmat = new T.PointsMaterial({ color: 0xf2fbff, size: size, transparent: true, opacity: opacity, depthWrite: false, sizeAttenuation: true, blending: T.AdditiveBlending });
      if (dropTex) { wmat.map = dropTex; wmat.alphaTest = 0.04; }
      var pts = new T.Points(geo, wmat);
      pts.userData.speed = speed;
      pts.userData.spread = spread;
      pts.userData.vel = new Float32Array(count * 3);
      pts.frustumCulled = false;
      g.add(pts); return pts;
    }
    var low = !!this._propLow;
    var waterFine = makeWater(low ? 360 : 760, .028, .66, 1.85, .055);
    var waterStreaks = makeWater(low ? 110 : 210, .044, .54, 2.55, .030);
    var sprayMat = new T.MeshBasicMaterial({ color: 0xbfe9ff, transparent: true, opacity: .068, side: T.DoubleSide, depthWrite: false, blending: T.AdditiveBlending });
    var sprayOuter = new T.Mesh(new T.CylinderGeometry(.092, .255, 1, 20, 1, true), sprayMat); g.add(sprayOuter);
    var sprayMat2 = new T.MeshBasicMaterial({ color: 0xe6f8ff, transparent: true, opacity: .10, side: T.DoubleSide, depthWrite: false, blending: T.AdditiveBlending });
    var sprayInner = new T.Mesh(new T.CylinderGeometry(.070, .145, 1, 16, 1, true), sprayMat2); g.add(sprayInner);
    sprayOuter.renderOrder = 3; sprayInner.renderOrder = 4;
    // Steam sprites (cheap Points, no simulation).
    var c = document.createElement('canvas'); c.width = c.height = 64; var cx = c.getContext('2d'); var gr = cx.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, 'rgba(255,255,255,.5)'); gr.addColorStop(.55, 'rgba(255,255,255,.16)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); cx.fillStyle = gr; cx.fillRect(0, 0, 64, 64);
    var stex = new T.CanvasTexture(c); var S = low ? 48 : 80, spos = new Float32Array(S * 3);
    for (var j = 0; j < S; j++) { spos[j * 3] = (Math.random() - .5) * .55; spos[j * 3 + 1] = .10 + Math.random() * 1.75; spos[j * 3 + 2] = -.08 + (Math.random() - .5) * .45; }
    var sgeo = new T.BufferGeometry(); sgeo.setAttribute('position', new T.BufferAttribute(spos, 3));
    var steam = new T.Points(sgeo, new T.PointsMaterial({ map: stex, color: 0xffffff, size: .50, transparent: true, opacity: .15, depthWrite: false }));
    steam.frustumCulled = false; g.add(steam);
    var light = new T.PointLight(0x9fd6ff, .85, 3.6); light.position.set(0, 2.02, -.05); g.add(light);
    this.showerGroup = g; this.showerWater = [waterFine, waterStreaks]; this.showerSteam = steam; this.showerLight = light;
    this.showerHead = head; this.showerTray = tray;
    this.showerSprays = [sprayOuter, sprayInner];
    this.showerOn = false; this.showerMode = ''; this.showerT = 0;
    this.scene.add(g);
  };
  // Emitter basis in shower-group local space, derived from the real head world
  // transform, so moving/rotating the shower or avatar never detaches the stream.
  Avatar3DClient.prototype._showerEmitterLocal = function () {
    var T = root.THREE, head = this.showerHead, g = this.showerGroup;
    if (!T || !head || !g) return null;
    if (!this._showerEmit) {
      this._showerEmit = {
        center: new T.Vector3(), dir: new T.Vector3(), right: new T.Vector3(), up: new T.Vector3(),
        end: new T.Vector3(), m: new T.Matrix4(), q: new T.Quaternion(), down: new T.Vector3(0, -1, 0),
        v: new T.Vector3()
      };
    }
    var e = this._showerEmit;
    g.updateWorldMatrix(true, false); head.updateWorldMatrix(true, false);
    e.m.copy(g.matrixWorld).invert().multiply(head.matrixWorld);
    // Underside centre of the cylindrical head (head height .038 m).
    e.center.set(0, -0.022, 0).applyMatrix4(e.m);
    e.dir.set(0, -1, 0).transformDirection(e.m).normalize();
    e.right.set(1, 0, 0).transformDirection(e.m).normalize();
    e.up.crossVectors(e.dir, e.right).normalize();
    // The head has an elliptical aperture; keep the stream within its rim.
    var headScaleX = Math.hypot(e.m.elements[0], e.m.elements[1], e.m.elements[2]) || 1;
    var headScaleY = Math.hypot(e.m.elements[4], e.m.elements[5], e.m.elements[6]) || 1;
    e.radius = Math.max(0.055, Math.min(0.115, 0.118 * Math.min(headScaleX, headScaleY) * 0.82));
    return e;
  };
  Avatar3DClient.prototype._resetShowerDrop = function (pts, arr, vel, i, emit, atStart) {
    var T = root.THREE, e = emit;
    var a = Math.random() * Math.PI * 2, rr = Math.sqrt(Math.random()) * e.radius;
    var ox = Math.cos(a) * rr, oy = Math.sin(a) * rr;
    var px = e.center.x + e.right.x * ox + e.up.x * oy;
    var py = e.center.y + e.right.y * ox + e.up.y * oy;
    var pz = e.center.z + e.right.z * ox + e.up.z * oy;
    var speed = pts.userData.speed * (0.88 + Math.random() * 0.24);
    var spread = pts.userData.spread * (0.35 + Math.random() * 0.65);
    // Mostly gravity/down-axis, with a small outward cone from the aperture edge.
    vel[i] = e.dir.x * speed + (e.right.x * ox + e.up.x * oy) / e.radius * spread;
    vel[i + 1] = e.dir.y * speed + (e.right.y * ox + e.up.y * oy) / e.radius * spread;
    vel[i + 2] = e.dir.z * speed + (e.right.z * ox + e.up.z * oy) / e.radius * spread;
    // Both initial seeding and floor resets spawn strictly inside the head
    // aperture; no particle is ever created mid-air or inside the avatar.
    arr[i] = px; arr[i + 1] = py; arr[i + 2] = pz;
  };
  Avatar3DClient.prototype._seedShowerWater = function () {
    var emit = this._showerEmitterLocal();
    if (!emit || !this.showerWater) return;
    for (var w = 0; w < this.showerWater.length; w++) {
      var pts = this.showerWater[w];
      var arr = pts.geometry.attributes.position.array, vel = pts.userData.vel;
      var count = arr.length / 3;
      for (var i = 0; i < count; i++) {
        this._resetShowerDrop(pts, arr, vel, i * 3, emit, true);
      }
      pts.geometry.attributes.position.needsUpdate = true;
      pts.geometry.computeBoundingSphere();
    }
    this._fitShowerBeam(emit);
  };
  Avatar3DClient.prototype._fitShowerBeam = function (emit, floorY) {
    var T = root.THREE;
    if (!T || !emit || !this.showerSprays) return;
    floorY = floorY == null ? 0.072 : floorY;
    var dy = emit.dir.y;
    var t = dy < -0.05 ? (floorY - emit.center.y) / dy : 1.85;
    t = Math.max(0.6, Math.min(2.4, t));
    var length = t;
    var e = this._showerEmit;
    e.end.copy(emit.center).addScaledVector(emit.dir, length);
    e.q.setFromUnitVectors(e.down, emit.dir);
    for (var i = 0; i < this.showerSprays.length; i++) {
      var sp = this.showerSprays[i];
      if (!sp) continue;
      sp.position.copy(emit.center).addScaledVector(emit.dir, length * 0.5);
      sp.quaternion.copy(e.q);
      sp.scale.set(1, length, 1);
      sp.visible = true;
    }
    if (this.showerLight) this.showerLight.position.copy(emit.center).addScaledVector(emit.dir, 0.06);
  };
  Avatar3DClient.prototype.startShower = function (mode) {
    if (!this.showerGroup) return;
    mode = mode || 'run';
    this.showerOn = true; this.showerMode = mode; this.showerGroup.visible = true; this.showerT = 0;
    if (this._aptPlaceShower) this._aptPlaceShower();
    this._seedShowerWater();
    this.sceneEffect = mode;
    this._startShowerSound();
    this._groundPose();
    this._frame();
    if (this.root) this.root.traverse(function (o) {
      if (o.isMesh && o.material) {
        if (o.material.roughness != null && o.userData.origR === undefined) o.userData.origR = o.material.roughness;
        o.material.roughness = Math.max(.14, (o.userData.origR == null ? .5 : o.userData.origR) * .55);
        if (o.material.color && o.userData.origC === undefined) o.userData.origC = o.material.color.getHex();
      }
    });
  };
  Avatar3DClient.prototype.setShowerMode = function (m) { this.showerMode = m || 'run'; this.showerT = 0; };
  Avatar3DClient.prototype.stopShower = function () {
    this.showerOn = false; this.showerMode = '';
    if (['run', 'hair', 'soap', 'rinse'].indexOf(this.sceneEffect) >= 0) this.sceneEffect = '';
    if (this.showerGroup) this.showerGroup.visible = false; this._stopShowerSound();
    this._groundPose();
    this._frame();
    if (this.root) this.root.traverse(function (o) { if (o.isMesh && o.material && o.userData.origR !== undefined) { o.material.roughness = o.userData.origR; } });
    ['b__L_UpperArm__', 'b__R_UpperArm__', 'b__L_Forearm__', 'b__R_Forearm__', 'b__Head__', 'b__L_Hand__', 'b__R_Hand__'].forEach(function (n) {
      if (this.bones && this.bones[n] && this.rest[n]) this.bones[n].quaternion.copy(this.rest[n]);
    }, this);
  };
  Avatar3DClient.prototype._startShowerSound = function () {
    try {
      if (this._showerAudio) return;
      var AC = root.AudioContext || root.webkitAudioContext; if (!AC) return;
      var ctx = new AC(); var len = ctx.sampleRate * 2; var buf = ctx.createBuffer(1, len, ctx.sampleRate); var d = buf.getChannelData(0);
      for (var i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * .32;
      var src = ctx.createBufferSource(); src.buffer = buf; src.loop = true;
      var flt = ctx.createBiquadFilter(); flt.type = 'bandpass'; flt.frequency.value = 2300; flt.Q.value = .55;
      var flt2 = ctx.createBiquadFilter(); flt2.type = 'lowpass'; flt2.frequency.value = 5200;
      var g = ctx.createGain(); g.gain.value = .038;
      src.connect(flt); flt.connect(flt2); flt2.connect(g); g.connect(ctx.destination); src.start();
      this._showerAudio = { ctx: ctx, src: src, gain: g };
    } catch (e) {}
  };
  Avatar3DClient.prototype._stopShowerSound = function () {
    try { if (this._showerAudio) { this._showerAudio.src.stop(); this._showerAudio.ctx.close(); } } catch (e) {}
    this._showerAudio = null;
  };
  Avatar3DClient.prototype._showerStep = function (dt) {
    var T = root.THREE; dt = Math.max(0.001, Math.min(0.06, Number(dt) || 0.016)); this.showerT += dt;
    var self = this;
    var emit = this._showerEmitterLocal();
    if (!emit) return;
    this._fitShowerBeam(emit, 0.072);
    if (this.showerWater) {
      this.showerWater.forEach(function (pts, idx) {
        if (!pts || pts.visible === false) return;
        var arr = pts.geometry.attributes.position.array, vel = pts.userData.vel || (pts.userData.vel = new Float32Array(arr.length));
        var count = arr.length / 3;
        for (var k = 0; k < count; k++) {
          var i = k * 3;
          if (!vel[i] && !vel[i + 1] && !vel[i + 2]) self._resetShowerDrop(pts, arr, vel, i, emit, true);
          arr[i] += vel[i] * dt;
          arr[i + 1] += vel[i + 1] * dt;
          arr[i + 2] += vel[i + 2] * dt;
          var radial = Math.hypot(arr[i] - emit.center.x, arr[i + 2] - emit.center.z);
          if (arr[i + 1] <= 0.072 || radial > 0.56) {
            self._resetShowerDrop(pts, arr, vel, i, emit, false);
          }
        }
        pts.geometry.attributes.position.needsUpdate = true;
        pts.geometry.computeBoundingSphere();
      });
    }
    if (this.showerSteam) {
      var sa = this.showerSteam.geometry.attributes.position.array;
      for (var j = 0; j < sa.length; j += 3) {
        sa[j + 1] += dt * .11;
        if (sa[j + 1] > 2.08) { sa[j + 1] = 0.10; sa[j] = emit.center.x + (Math.random() - .5) * .22; sa[j + 2] = emit.center.z + (Math.random() - .5) * .18; }
        sa[j] += Math.sin((this.showerT + sa[j + 1]) * .7) * dt * .015;
      }
      this.showerSteam.geometry.attributes.position.needsUpdate = true;
    }
    if (this.showerLight) this.showerLight.intensity = (.84 + Math.sin(this.showerT * 1.2) * .06) * (this.cylLight || 1);
    if (this.showerSprays) this.showerSprays.forEach(function (sp, i) { sp.material.opacity = (i ? .105 : .075) * (.9 + Math.sin(this.showerT * 2.2 + i) * .08); }, this);
    var b = this.bones, r = this.rest; if (!b) return;
    var t = this.showerT, mode = this.showerMode;
    function add(name, x, y, z) {
      if (b[name] && r[name]) b[name].quaternion.copy(r[name]).multiply(new T.Quaternion().setFromEuler(new T.Euler(x, y, z)));
    }
    if (mode === 'hair') {
      add('b__Head__', 0.07 + 0.04 * Math.sin(t * .7), 0.07 * Math.sin(t * .55), 0.03 * Math.sin(t * .4));
      add('b__Neck__', 0.03 + 0.015 * Math.sin(t * .7), 0.025 * Math.sin(t * .55), 0);
    } else if (mode === 'soap') {
      add('b__Head__', .04 + .015 * Math.sin(t * .5), .09 * Math.sin(t * .4), .02 * Math.sin(t * .3));
      add('b__Neck__', .02, .03 * Math.sin(t * .4), 0);
    } else if (mode === 'rinse') {
      add('b__Head__', -.04, .20 * Math.sin(t * .65), .07 * Math.sin(t * .45));
      add('b__Neck__', -.02, .06 * Math.sin(t * .65), .02 * Math.sin(t * .45));
    } else {
      add('b__Head__', .03 + .02 * Math.sin(t * .45), .07 * Math.sin(t * .35), .015 * Math.sin(t * .25));
      add('b__Neck__', .01, .02 * Math.sin(t * .35), 0);
    }  };

  Avatar3DClient.prototype._buildScenes = function () {
    var T = root.THREE;
    this.sceneGroups = {};
    var self = this;
    function addGroup(name, build) {
      var g = new T.Group(); g.visible = false; build(g); g.userData.baseScale = 1; self.scene.add(g); self.sceneGroups[name] = g;
    }
    function mat(color, opts) { return new T.MeshStandardMaterial(Object.assign({ color: new T.Color(color).convertSRGBToLinear(), roughness: .72, metalness: .02 }, opts || {})); }
    function texMat(file, rx, ry, fallback, opts) {
      var m = mat(fallback || 0x808890, opts);
      try {
        var url = '/static/avatar3d/scenes/' + file;
        new T.TextureLoader().load(url, function (t) {
          t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(rx || 1, ry || 1);
          if (T.sRGBEncoding !== undefined) t.encoding = T.sRGBEncoding;
          t.anisotropy = 4;
          m.map = t; m.color.setHex(0xffffff); m.needsUpdate = true;
        });
      } catch (e) {}
      return m;
    }
    function canvasTex(w, h, draw) {
      var c = document.createElement('canvas'); c.width = w; c.height = h;
      draw(c.getContext('2d'), w, h);
      var t = new T.CanvasTexture(c);
      if (T.sRGBEncoding !== undefined) t.encoding = T.sRGBEncoding;
      return t;
    }
    function box(g, w, h, d, x, y, z, color, opts) {
      var m = new T.Mesh(new T.BoxGeometry(w, h, d), color && color.isMaterial ? color : mat(color, opts)); m.position.set(x, y, z); g.add(m); return m;
    }
    function ball(g, r, x, y, z, color, opts, sx, sy, sz) {
      var m = new T.Mesh(new T.SphereGeometry(r, 16, 12), mat(color, opts)); m.position.set(x, y, z);
      if (sx != null) m.scale.set(sx, sy, sz); g.add(m); return m;
    }
    function cyl(g, rt, rb, h, x, y, z, color, opts, seg) {
      var m = new T.Mesh(new T.CylinderGeometry(rt, rb, h, seg || 20), color && color.isMaterial ? color : mat(color, opts)); m.position.set(x, y, z); g.add(m); return m;
    }
    function cylBetween(g, ax, ay, az, bx, by, bz, r, color, opts, seg) {
      var A = new T.Vector3(ax, ay, az), B = new T.Vector3(bx, by, bz), d = new T.Vector3().subVectors(B, A);
      var len = d.length(); if (len < 1e-5) len = 0.001;
      var m = new T.Mesh(new T.CylinderGeometry(r, r, len, seg || 10), color && color.isMaterial ? color : mat(color, opts));
      m.position.copy(A).add(B).multiplyScalar(.5);
      m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), d.normalize());
      g.add(m); return m;
    }
    function floor(g, radius, color) {
      var m = new T.Mesh(new T.CylinderGeometry(radius, radius, .025, 48), mat(color, { roughness: .86 }));
      m.position.y = -.012; g.add(m); return m;
    }
    function floorTextured(g, radius, file, rx, ry, fallback, opts) {
      var m = new T.Mesh(new T.CylinderGeometry(radius, radius, .025, 48), texMat(file, rx, ry, fallback, opts));
      m.position.y = -.012; g.add(m); return m;
    }
    var _unitBox = new T.BoxGeometry(1, 1, 1), _matCache = {}, _duskTex = null;
    function sharedMat(color, opts) {
      var key = String(color) + '|' + JSON.stringify(opts || {});
      if (!_matCache[key]) _matCache[key] = mat(color, opts);
      return _matCache[key];
    }
    function bx(g, w, h, d, x, y, z, color, opts, ry) {
      var m = new T.Mesh(_unitBox, color && color.isMaterial ? color : sharedMat(color, opts));
      m.position.set(x, y, z); m.scale.set(w, h, d); if (ry) m.rotation.y = ry; g.add(m); return m;
    }
    // Collapse all static unit-box meshes with the same material into one
    // InstancedMesh (huge draw-call reduction for the detailed kitchen/study).
    function collapseUnitBoxes(g) {
      var buckets = {}, order = [], remove = [];
      g.children.forEach(function (m) {
        if (!m.isMesh || m.geometry !== _unitBox || !m.material || Array.isArray(m.material) || m.userData.keep) return;
        var key = m.material.uuid;
        if (!buckets[key]) { buckets[key] = { mat: m.material, meshes: [] }; order.push(key); }
        buckets[key].meshes.push(m); remove.push(m);
      });
      remove.forEach(function (m) { g.remove(m); });
      order.forEach(function (key) {
        var b = buckets[key], inst = new T.InstancedMesh(_unitBox, b.mat, b.meshes.length);
        var mat4 = new T.Matrix4();
        b.meshes.forEach(function (m, i) { m.updateMatrix(); inst.setMatrixAt(i, m.matrix); });
        inst.instanceMatrix.needsUpdate = true; inst.frustumCulled = false; g.add(inst);
      });
    }
    function duskWindowTexture() {
      if (_duskTex) return _duskTex;
      _duskTex = canvasTex(768, 320, function (ctx, w, h) {
        var sky = ctx.createLinearGradient(0, 0, 0, h);
        sky.addColorStop(0, '#263a59'); sky.addColorStop(.52, '#7a87a4');
        sky.addColorStop(.82, '#e6a383'); sky.addColorStop(1, '#ffc98f');
        ctx.fillStyle = sky; ctx.fillRect(0, 0, w, h);
        var seed = 4711;
        function rnd() { seed = seed * 16807 % 2147483647; return seed / 2147483647; }
        ['#71647a', '#414255', '#202836'].forEach(function (tone, layer) {
          for (var x = 0; x < w;) {
            var bw = 14 + Math.floor(rnd() * 44), top = h * (.48 + layer * .10) - rnd() * 72;
            ctx.fillStyle = tone; ctx.fillRect(x, top, bw, h - top);
            ctx.fillRect(x + 3, top - 5, Math.max(4, bw * .42), 7);
            for (var yy = top + 8; yy < h; yy += 9) for (var xx = x + 3; xx < x + bw - 3; xx += 7) {
              if (rnd() < .20) { ctx.fillStyle = rnd() < .55 ? '#ffd79f' : '#f7b97f'; ctx.fillRect(xx, yy, 3, 3); }
            }
            x += bw + 1;
          }
        });
        ctx.fillStyle = 'rgba(23,30,42,.35)'; ctx.fillRect(0, h * .86, w, h * .14);
      });
      return _duskTex;
    }
    function shadow(g, x, z, rx, rz, opacity) {
      var c = document.createElement('canvas'); c.width = c.height = 64; var cx = c.getContext('2d');
      var gr = cx.createRadialGradient(32, 32, 2, 32, 32, 32); gr.addColorStop(0, 'rgba(0,0,0,.42)'); gr.addColorStop(.6, 'rgba(0,0,0,.16)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      cx.fillStyle = gr; cx.fillRect(0, 0, 64, 64);
      var m = new T.Mesh(new T.PlaneGeometry(rx * 2, rz * 2), new T.MeshBasicMaterial({ map: new T.CanvasTexture(c), transparent: true, opacity: opacity == null ? .8 : opacity, depthWrite: false }));
      m.rotation.x = -Math.PI / 2; m.position.set(x, .003, z); g.add(m); return m;
    }
    function rug(g, w, d, color) { box(g, w, .015, d, 0, .008, .03, color, { roughness: .95 }); }
    function plant(g, x, z) {
      cyl(g, .085, .065, .16, x, .08, z, 0x3b3632, { roughness: .65 });
      for (var i = 0; i < 5; i++) {
        var a = i * 1.26; var leaf = ball(g, .09, x + Math.cos(a) * .07, .27 + (i % 2) * .06, z + Math.sin(a) * .07, 0x38664c, { roughness: .8 }, .55, 1.25, .35);
        leaf.rotation.z = Math.cos(a) * .5; leaf.rotation.x = Math.sin(a) * .45;
      }
    }
    function radialSprite(size, inner, mid, outer) {
      var c = document.createElement('canvas'); c.width = c.height = size; var cx = c.getContext('2d');
      var gr = cx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
      gr.addColorStop(0, inner); gr.addColorStop(.55, mid); gr.addColorStop(1, outer);
      cx.fillStyle = gr; cx.fillRect(0, 0, size, size);
      return new T.CanvasTexture(c);
    }
    addGroup('studio', function (g) {
      var pedestal = cyl(g, .55, .60, .06, 0, -.01, 0, 0x222932, { roughness: .28, metalness: .35 }, 48);
      var ring = new T.Mesh(new T.TorusGeometry(.555, .012, 8, 48), new T.MeshStandardMaterial({ color: 0x8ecbff, emissive: 0x2b73b8, emissiveIntensity: .7 })); ring.rotation.x = Math.PI / 2; ring.position.y = .022; g.add(ring);
      shadow(g, 0, 0, .5, .5, .7);
    });
    // One dusk panorama shared by all rooms. Bake the skyline, lit windows
    // and walnut slats once instead of rendering hundreds of small meshes.
    var panorama, weave, halo;
    function penthouse(g, bed) {
      if (!panorama) {
        var c = document.createElement('canvas'); c.width = 1536; c.height = 512;
        var ctx = c.getContext('2d'), sky = ctx.createLinearGradient(0, 0, 0, 400);
        sky.addColorStop(0, '#253958'); sky.addColorStop(.58, '#7887a5');
        sky.addColorStop(.87, '#e3a58a'); sky.addColorStop(1, '#fcc18a');
        ctx.fillStyle = sky; ctx.fillRect(0, 0, c.width, c.height);
        var seed = 79;
        function rand() { seed = seed * 16807 % 2147483647; return seed / 2147483647; }
        ['#776679', '#434458', '#222b3a'].forEach(function (tone, layer) {
          for (var x = 0; x < c.width;) {
            var w = 16 + Math.floor(rand() * 52), y = 355 + layer * 31 - Math.floor(rand() * 116);
            ctx.fillStyle = tone; ctx.fillRect(x, y, w, 512 - y);
            ctx.fillRect(x + 4, y - 6, w / 2, 8);
            for (var j = y + 6; j < 512; j += 8) {
              for (var i = x + 3; i < x + w - 4; i += 7) {
                ctx.fillStyle = rand() < .18 ? '#ffd59f' : 'rgba(0,0,20,.17)';
                ctx.fillRect(i, j, 4, 3);
              }
            }
            x += w;
          }
        });
        for (var p = 0; p < c.width; p += 192) {
          ctx.fillStyle = '#1c2026'; ctx.fillRect(p, 0, 7, 512);
          ctx.fillStyle = '#ab8670'; ctx.fillRect(p, 0, 1, 512);
        }
        for (var s = 0; s < 232; s += 8) {
          [s, c.width - s - 8].forEach(function (left) {
            ctx.fillStyle = '#291d1a'; ctx.fillRect(left, 0, 8, 512);
            ctx.fillStyle = '#73503a'; ctx.fillRect(left, 0, 6, 512);
            ctx.fillStyle = '#ae805b'; ctx.fillRect(left, 0, 1, 512);
          });
        }
        var texture = new T.CanvasTexture(c); texture.encoding = T.sRGBEncoding;
        panorama = new T.MeshBasicMaterial({ map: texture, toneMapped: false });

        var cloth = document.createElement('canvas'); cloth.width = cloth.height = 128;
        var loom = cloth.getContext('2d');
        loom.fillStyle = '#fff'; loom.fillRect(0, 0, 128, 128);
        for (var row = 0; row < 128; row += 2) {
          loom.fillStyle = 'rgba(0,0,0,' + (.02 + rand() * .12) + ')';
          loom.fillRect(row, 0, 1, 128); loom.fillRect(0, row, 128, 1);
          for (var col = row % 4; col < 128; col += 4) loom.fillRect(col, row, 2, 1);
        }
        weave = new T.CanvasTexture(cloth); weave.wrapS = weave.wrapT = T.RepeatWrapping;
        var bloom = document.createElement('canvas'); bloom.width = bloom.height = 128;
        var brush = bloom.getContext('2d'), aura = brush.createRadialGradient(64, 64, 0, 64, 64, 64);
        aura.addColorStop(0, 'rgba(255,154,65,.82)');
        aura.addColorStop(.33, 'rgba(255,154,65,.31)');
        aura.addColorStop(1, 'rgba(255,154,65,0)');
        brush.fillStyle = aura; brush.fillRect(0, 0, 128, 128);
        halo = new T.SpriteMaterial({ map: new T.CanvasTexture(bloom), transparent: true, opacity: .53, blending: T.AdditiveBlending, depthWrite: false });
      }
      var wall = new T.Mesh(new T.PlaneGeometry(10.8, 3.6), panorama);
      wall.position.set(0, 1.8, -3.1); g.add(wall);
      var glow = { emissive: 0xff9a41, emissiveIntensity: .85 };
      box(g, 11, .04, 8, 0, -.02, .87, 0x70503e);
      box(g, 10.8, .15, .16, 0, .075, -3, 0x302724);
      box(g, 10.8, .014, .02, 0, .15, -2.94, 0xffdb94, glow);
      box(g, 4, .005, 3.55, 0, .0025, -.8, 0x736458);
      box(g, 3.88, .005, 3.43, 0, .003, -.8, 0xafa092);
      g.userData.contact = shadow(g, 0, 0, .45, .29, 1);
      g.userData.contact.position.y = .008;
      shadow(g, 0, -1.35, 2.25, 1.64, 1).position.y = .007;
      var light = new T.PointLight(0xffad6a, .65, 3.8);
      light.position.set(bed ? 0 : -1.6, 1.45, -2.12); g.add(light);
      var furniture = new T.Group(); g.add(furniture); g.userData.support = furniture;

      g.userData.shade = shadow(furniture, 0, -1, .41, .32, .94);
      g.userData.shade.position.y = bed ? .552 : .442;
      // Rounded upholstery with planar contact patches. Project only the
      // border vertices onto the radius and share normals across seams.
      function pad(w, h, d, x, y, z, color, radius) {
        var geo = new T.BoxGeometry(w, h, d, 5, 5, 5);
        var pos = geo.attributes.position, normal = geo.attributes.normal;
        var half = new T.Vector3(w, h, d).multiplyScalar(.5);
        var core = half.clone().subScalar(radius), v = new T.Vector3(), n = new T.Vector3();
        for (var k = 0; k < pos.count; k++) {
          v.fromBufferAttribute(pos, k);
          ['x', 'y', 'z'].forEach(function (axis) {
            var t = v[axis] / half[axis];
            n[axis] = Math.sign(t) * Math.max(0, Math.abs(t) - .2);
            v[axis] = Math.sign(t) * core[axis];
          });
          n.normalize(); v.addScaledVector(n, radius);
          // UV scale in metres, independent of the cushion dimensions.
          geo.attributes.uv.setXY(k, (normal.getX(k) ? v.z : v.x) * 2, (normal.getY(k) ? v.z : v.y) * 2);
          pos.setXYZ(k, v.x, v.y, v.z); normal.setXYZ(k, n.x, n.y, n.z);
        }
        var m = new T.Mesh(geo, mat(color, { roughness: .94, map: weave }));
        m.position.set(x, y, z); furniture.add(m); return m;
      }
      function lamp(x, y, z) {
        var spill = new T.Sprite(halo);
        spill.scale.set(1.45, 1.65, 1); spill.position.set(x, y + .43, z - .23); g.add(spill);
        cyl(g, .105, .13, .03, x, y + .015, z, 0x514138);
        cyl(g, .014, .018, .41, x, y + .22, z, 0xb78b50);
        cyl(g, .15, .19, .23, x, y + .43, z, 0xffdbab, glow, 32);
      }
      if (bed) {
        box(furniture, 1.86, .14, 2.08, 0, .075, -1.5, 0x302522);
        pad(2.04, .23, 2.26, 0, .235, -1.5, 0x685049, .045);
        pad(1.96, .20, 2.2, 0, .45, -1.5, 0xe7d9c7, .055);
        pad(2.16, 1.18, .13, 0, .60, -2.70, 0x52423e, .05);
        for (var q = -2; q <= 2; q++) pad(.41, .80, .105, q * .414, .76, -2.623, 0x997966, .045);
        box(g, 3.54, 1.04, .08, 0, .52, -2.84, 0x49332b);
        box(g, 3.54, .02, .04, 0, 1.05, -2.84, 0xffc882, glow);
        [-1, 1].forEach(function (side) {
          pad(.54, .19, .41, side * .68, .64, -2.31, 0xfff1de, .09).rotation.x = .18;
          pad(.42, .24, .20, side * .69, .66, -2.04, 0x476669, .08);
          var x = side * 1.41;
          box(g, .46, .22, .39, x, .11, -2.47, 0x33231f);
          box(g, .58, .30, .51, x, .36, -2.47, 0x784c36);
          box(g, .60, .03, .53, x, .525, -2.47, 0xd9bf9f);
          box(g, .14, .014, .026, x, .38, -2.21, 0xd2a569);
          lamp(x, .54, -2.47);
        });
      } else {
        box(furniture, 2.38, .13, .94, 0, .07, -1.22, 0x332824);
        pad(2.53, .18, 1.09, 0, .195, -1.215, 0x38494a, .05);
        pad(2.24, .16, .90, 0, .36, -1.13, 0x6a8583, .047);
        [-1, 1].forEach(function (side) {
          pad(.16, .48, 1.08, side * 1.20, .39, -1.215, 0x506969, .06);
          pad(1.115, .65, .21, side * .56, .60, -1.69, 0x587574, .08).rotation.x = -.08;
        });
        cyl(g, .17, .24, .41, -1.61, .21, -1.35, 0x4d3529);
        lamp(-1.61, .415, -1.35);
        var table = 1.04;
        shadow(g, table, -.09, .65, .55, .9).position.y = .008;
        cyl(g, .23, .29, .30, table, .155, -.09, 0x543a2d);
        cyl(g, .44, .42, .045, table, .325, -.09, 0xd1baa2, { roughness: .36 }, 40);
        box(g, .24, .034, .17, .96, .365, .01, 0x453531).rotation.y = .28;
        ball(g, .105, 1.18, .45, -.19, 0xa35737, {}, .86, 1.12, .86);
        cyl(g, .039, .05, .068, 1.18, .57, -.19, 0xa35737);
      }
    }
    addGroup('living', function (g) { penthouse(g, false); });
    addGroup('sofa', function (g) { penthouse(g, false); });
    addGroup('bedroom', function (g) { penthouse(g, true); });
    addGroup('fitness', function (g) {
      var gym = { props: {} };
      // Rubber floor from the approved SYB Crossfit package, plus a low training mat.
      floorTextured(g, .62, 'gym_rubber.png', 4, 4, 0x252a30, { roughness: .93, metalness: .02 });
      box(g, .60, .014, .44, 0, .012, .02, mat(0x1d2429, { roughness: .9 })); // top .019 near groundY .021
      box(g, .58, .006, .03, 0, .021, -.18, 0x9a6a36, { roughness: .8 });
      box(g, .58, .006, .03, 0, .021, .22, 0x9a6a36, { roughness: .8 });
      // Dark panelled back wall + mirror + posters + sign + timer.
      box(g, 1.28, 1.98, .06, 0, .99, -.59, 0x20242a, { roughness: .88 });
      for (var sx = -.56; sx <= .561; sx += .14) box(g, .024, 1.86, .022, sx, .96, -.552, 0x2a3037, { roughness: .78 });
      box(g, 1.28, .05, .09, 0, 1.98, -.55, 0x353c44, { roughness: .5, metalness: .3 });
      box(g, 1.28, .035, .075, 0, 1.52, -.548, 0x343b43, { roughness: .5, metalness: .3 });
      // Mirror (left) with pull-up bar above it
      box(g, .25, .68, .022, -.43, 1.12, -.542, 0x343b42, { roughness: .35, metalness: .45 });
      box(g, .215, .64, .012, -.43, 1.12, -.529, mat(0xaecbdb, { roughness: .06, metalness: .82 }));
      box(g, .02, .56, .004, -.485, 1.14, -.521, 0xd7edf7, { emissive: 0x8fc7e0, emissiveIntensity: .35, roughness: .1 });
      // Posters from the approved Crossfit pack (right of the avatar silhouette)
      [['poster_1.png', .265, 1.31], ['poster_2.png', .405, 1.31], ['poster_3.png', .545, 1.31]].forEach(function (p) {
        box(g, .135, .20, .014, p[1], p[2], -.548, 0x14171b, { roughness: .5 });
        var pm = new T.MeshStandardMaterial({ color: 0xffffff, roughness: .62, metalness: .02 });
        pm.map = null;
        try {
          new T.TextureLoader().load('/static/avatar3d/scenes/' + p[0], function (t) {
            if (T.sRGBEncoding !== undefined) t.encoding = T.sRGBEncoding;
            pm.map = t; pm.needsUpdate = true;
          });
        } catch (e) {}
        box(g, .12, .18, .008, p[1], p[2], -.541, pm);
      });
      // Timer face from SYB Crossfit Timer.
      var timerMat = new T.MeshStandardMaterial({ color: 0x20252b, roughness: .4, metalness: .25 });
      try {
        new T.TextureLoader().load('/static/avatar3d/scenes/timer_face.png', function (t) {
          if (T.sRGBEncoding !== undefined) t.encoding = T.sRGBEncoding;
          timerMat.map = t; timerMat.color.setHex(0xffffff); timerMat.emissive = new T.Color(0x6fd3ff); timerMat.emissiveMap = t; timerMat.emissiveIntensity = .25; timerMat.needsUpdate = true;
        });
      } catch (e) {}
      box(g, .16, .115, .035, .385, 1.64, -.53, 0x161a1e, { roughness: .45, metalness: .3 });
      box(g, .14, .095, .008, .385, 1.64, -.510, timerMat);
      // Neon wall sign (procedural, no external assets).
      var signTex = canvasTex(512, 96, function (cx, w, h) {
        cx.fillStyle = '#12181d'; cx.fillRect(0, 0, w, h);
        cx.strokeStyle = '#45e0d1'; cx.lineWidth = 4; cx.strokeRect(7, 7, w - 14, h - 14);
        cx.font = '700 44px -apple-system, "Helvetica Neue", Arial, sans-serif'; cx.textAlign = 'center'; cx.textBaseline = 'middle';
        cx.shadowColor = '#39d9ff'; cx.shadowBlur = 16; cx.fillStyle = '#dffcff';
        cx.fillText('FITNESSSTUDIO', w / 2, h / 2 + 2);
      });
      box(g, .42, .092, .016, .335, 1.885, -.538, 0x11161a, { roughness: .5 });
      box(g, .40, .075, .008, .335, 1.885, -.528, new T.MeshStandardMaterial({ map: signTex, roughness: .5, emissive: 0xffffff, emissiveMap: signTex, emissiveIntensity: .72 }));
      // Pull-up bar on the wall above the mirror (SYB Pullup_bar).
      var chrome = mat(0xc9d2da, { metalness: .85, roughness: .24 });
      cylBetween(g, -.56, 1.66, -.43, -.24, 1.66, -.43, .014, chrome, null, 12);
      box(g, .03, .15, .10, -.555, 1.66, -.49, 0x323941, { metalness: .5, roughness: .35 });
      box(g, .03, .15, .10, -.245, 1.66, -.49, 0x323941, { metalness: .5, roughness: .35 });
      [-.48, -.32].forEach(function (x) { box(g, .018, .13, .018, x, 1.66, -.45, 0x2a3037, { metalness: .4 }); });
      // --- Treadmill (left) ---
      box(g, .22, .055, .56, -.43, .085, -.06, 0x2b3138, { roughness: .55, metalness: .18 });
      box(g, .21, .022, .54, -.43, .040, -.06, 0x191d21, { roughness: .78 });
      var beltTex = canvasTex(64, 128, function (cx, w, h) {
        cx.fillStyle = '#14181c'; cx.fillRect(0, 0, w, h);
        cx.fillStyle = 'rgba(255,255,255,.085)'; cx.fillRect(0, 18, w, 4); cx.fillRect(0, 58, w, 4); cx.fillRect(0, 98, w, 4);
        cx.fillStyle = 'rgba(255,255,255,.04)'; cx.fillRect(0, 38, w, 2); cx.fillRect(0, 78, w, 2); cx.fillRect(0, 118, w, 2);
      });
      beltTex.wrapS = beltTex.wrapT = T.RepeatWrapping; beltTex.repeat.set(1, 2.4);
      var belt = new T.Mesh(new T.PlaneGeometry(.168, .49), new T.MeshStandardMaterial({ color: 0xffffff, map: beltTex, roughness: .82, metalness: .05 }));
      belt.rotation.x = -Math.PI / 2; belt.position.set(-.43, .117, -.06); g.add(belt);
      [-.526, -.334].forEach(function (x) { box(g, .02, .028, .56, x, .115, -.06, 0x3d454e, { metalness: .5, roughness: .35 }); });
      [-.526, -.334].forEach(function (x) { cylBetween(g, x, .11, -.335, x, .64, -.30, .014, 0x454e57, { metalness: .6, roughness: .3 }, 10); });
      var consoleG = new T.Group(); consoleG.position.set(-.43, .68, -.30); consoleG.rotation.x = -.30; g.add(consoleG);
      box(consoleG, .255, .145, .04, 0, 0, 0, 0x2b3239, { roughness: .45, metalness: .25 });
      box(consoleG, .17, .09, .008, 0, .006, .024, 0x0f151a, { roughness: .4 });
      var tFace = new T.MeshStandardMaterial({ color: 0x66e3ff, emissive: 0x1f9bd0, emissiveIntensity: .7, roughness: .4 });
      try {
        new T.TextureLoader().load('/static/avatar3d/scenes/timer_face.png', function (t) {
          if (T.sRGBEncoding !== undefined) t.encoding = T.sRGBEncoding;
          t.center.set(.5, .5); t.rotation = Math.PI / 2;
          tFace.map = t; tFace.color.setHex(0xffffff); tFace.emissiveMap = t; tFace.needsUpdate = true;
        });
      } catch (e) {}
      box(consoleG, .15, .075, .004, 0, .006, .030, tFace);
      [-.088, .088].forEach(function (x) { box(consoleG, .028, .028, .008, x, -.046, .024, 0xe05a3c, { emissive: 0x7a2414, emissiveIntensity: .4 }); });
      [-.508, -.352].forEach(function (x) { cylBetween(g, x, .56, -.27, x, .58, -.10, .017, 0x1d2125, { roughness: .8 }, 10); });
      box(g, .06, .012, .08, -.43, .116, .215, 0x333b43, { metalness: .3 });
      gym.beltTex = beltTex;
      // --- Rower (right) ---
      box(g, .06, .045, .58, .44, .12, -.055, 0x2e353c, { roughness: .5, metalness: .2 });
      box(g, .085, .035, .58, .44, .078, -.055, 0x3e464f, { metalness: .4, roughness: .4 });
      box(g, .08, .10, .05, .44, .045, .21, 0x262c32, { metalness: .35 });
      box(g, .10, .18, .06, .44, .16, -.36, 0x262d33, { roughness: .5, metalness: .2 });
      var rowerFly = new T.Group(); rowerFly.position.set(.44, .20, -.323); g.add(rowerFly);
      var flyTex = canvasTex(64, 64, function (cx) { cx.fillStyle = '#1b2228'; cx.fillRect(0, 0, 64, 64); cx.strokeStyle = '#93a3ad'; cx.lineWidth = 4; cx.beginPath(); cx.arc(32, 32, 22, 0, Math.PI * 2); cx.stroke(); for (var i = 0; i < 4; i++) { cx.beginPath(); cx.moveTo(32, 32); cx.lineTo(32 + Math.cos(i * Math.PI / 2) * 24, 32 + Math.sin(i * Math.PI / 2) * 24); cx.stroke(); } });
      var flyDisc = new T.Mesh(new T.CircleGeometry(.070, 24), new T.MeshStandardMaterial({ map: flyTex, roughness: .42, metalness: .3 })); rowerFly.add(flyDisc);
      rowerFly.add(new T.Mesh(new T.TorusGeometry(.072, .010, 6, 24), mat(0xaeb8c0, { metalness: .8, roughness: .25 })));
      var rowerSeat = box(g, .13, .035, .14, .44, .155, -.04, 0x24292e, { roughness: .72 });
      box(g, .30, .012, .045, .44, .105, -.02, 0x424b54, { metalness: .4, roughness: .4 });
      var rowerHandle = new T.Group(); rowerHandle.position.set(.44, .40, -.22); g.add(rowerHandle);
      cylBetween(rowerHandle, -.095, 0, 0, .095, 0, 0, .014, 0x1c2126, { roughness: .8 }, 10);
      box(rowerHandle, .022, .02, .05, 0, .0, 0.02, 0x303840, { metalness: .5 });
      cylBetween(g, .44, .40, -.22, .44, .28, -.325, .006, 0x8a949c, { roughness: .5 }, 8);
      [-.06, .06].forEach(function (dx) { box(g, .055, .016, .11, .44 + dx, .185, -.30, 0x20252a, { roughness: .85 }); });
      gym.rowerFly = rowerFly; gym.rowerSeat = rowerSeat; gym.rowerHandle = rowerHandle;
      // --- Bike_Erg (rear right) ---
      var bikeX = .27, bikeZ = -.445;
      var bikeWheel = new T.Group(); bikeWheel.position.set(bikeX, .235, bikeZ); g.add(bikeWheel);
      var bw = new T.Mesh(new T.CylinderGeometry(.095, .095, .052, 24), mat(0x2f373e, { roughness: .45, metalness: .25 })); bw.rotation.x = Math.PI / 2; bikeWheel.add(bw);
      var bikeRim = new T.Mesh(new T.TorusGeometry(.092, .012, 6, 28), mat(0xb7c1ca, { metalness: .82, roughness: .25 })); bikeWheel.add(bikeRim);
      var spokeMat = mat(0x9aa6af, { metalness: .7, roughness: .3 });
      for (var si = 0; si < 3; si++) { var sp = new T.Mesh(new T.BoxGeometry(.012, .15, .008), spokeMat); sp.rotation.z = si * Math.PI / 3; sp.position.z = .032; bikeWheel.add(sp); }
      var bikeCrank = new T.Group(); bikeCrank.position.set(bikeX, .235, bikeZ + .045); g.add(bikeCrank);
      var crankArm = new T.Mesh(new T.BoxGeometry(.022, .16, .012), mat(0x434d56, { metalness: .55, roughness: .35 })); bikeCrank.add(crankArm);
      [-.076, .076].forEach(function (dy) {
        var pedal = new T.Mesh(new T.BoxGeometry(.07, .016, .05), mat(0x1d2227, { roughness: .8 })); pedal.position.set(0, dy, .02); bikeCrank.add(pedal);
      });
      var bikeMat = mat(0x46515b, { metalness: .5, roughness: .36 });
      cylBetween(g, bikeX, .235, bikeZ, bikeX - .10, .30, bikeZ, .017, bikeMat, null, 10);
      cylBetween(g, bikeX - .10, .30, bikeZ, bikeX - .16, .56, bikeZ, .022, bikeMat, null, 10);
      cylBetween(g, bikeX, .235, bikeZ, bikeX + .12, .37, bikeZ, .018, bikeMat, null, 10);
      cylBetween(g, bikeX + .12, .37, bikeZ, bikeX + .14, .66, bikeZ, .020, bikeMat, null, 10);
      cylBetween(g, bikeX - .06, .44, bikeZ, bikeX + .10, .46, bikeZ, .015, bikeMat, null, 10);
      box(g, .045, .018, .25, bikeX + .15, .675, bikeZ + .02, 0x1d2227, { roughness: .85 });
      box(g, .14, .03, .10, bikeX - .165, .575, bikeZ, 0x1e2328, { roughness: .8 });
      box(g, .05, .025, .11, bikeX + .12, .37, bikeZ + .0, 0x2a3037, { metalness: .4 });
      box(g, .09, .045, .11, bikeX - .02, .06, bikeZ, 0x262c32, { metalness: .3 });
      gym.bikeWheel = bikeWheel; gym.bikeCrank = bikeCrank;
      // --- Bench press rack (rear left) ---
      var benchX = -.19, benchZ = -.42;
      box(g, .33, .055, .16, benchX, .30, benchZ, 0x1f2429, { roughness: .8 });
      box(g, .29, .018, .13, benchX, .335, benchZ, 0x5a2d2d, { roughness: .78 });
      cylBetween(g, benchX - .11, .28, benchZ, benchX - .12, .02, benchZ, .018, 0x3c444c, { metalness: .5 }, 10);
      cylBetween(g, benchX + .11, .28, benchZ, benchX + .12, .02, benchZ, .018, 0x3c444c, { metalness: .5 }, 10);
      var rackMat = mat(0x3e4650, { metalness: .55, roughness: .33 });
      [-.31, -.07].forEach(function (x) { [-.505, -.335].forEach(function (z) { box(g, .032, .58, .032, x, .29, z, rackMat); box(g, .07, .018, .07, x, .012, z, 0x2a3037, { metalness: .4 }); }); });
      box(g, .032, .032, .19, -.31, .50, -.42, rackMat); box(g, .032, .032, .19, -.07, .50, -.42, rackMat);
      var pressBar = new T.Group(); pressBar.position.set(benchX, .48, benchZ); g.add(pressBar);
      cylBetween(pressBar, 0, 0, -.105, 0, 0, .105, .012, chrome, null, 10);
      [-.075, .075].forEach(function (z) {
        var plate = new T.Mesh(new T.CylinderGeometry(.056, .056, .026, 18), mat(0x22272c, { roughness: .55, metalness: .25 })); plate.rotation.x = Math.PI / 2; plate.position.z = z; pressBar.add(plate);
      });
      box(pressBar, .035, .035, .035, 0, .11, -.008, 0x303841, { metalness: .4 }); // stop marker
      gym.pressBar = pressBar; gym.pressBaseY = .48;
      // --- Floor props: dumbbells, kettlebell, med ball, box jump ---
      function dumbbell(g, x, y, z, rot) {
        var d = new T.Group(); d.position.set(x, y, z); d.rotation.y = rot || 0; g.add(d);
        cylBetween(d, -.075, 0, 0, .075, 0, 0, .014, 0x9aa4ad, { metalness: .8, roughness: .28 }, 10);
        [-.085, .085].forEach(function (dx) {
          var w = new T.Mesh(new T.CylinderGeometry(.036, .036, .04, 12), mat(0x181c20, { roughness: .6, metalness: .25 })); w.rotation.z = Math.PI / 2; w.position.x = dx; d.add(w);
        });
      }
      dumbbell(g, -.42, .038, .28, .35); dumbbell(g, -.31, .038, .32, -.25);
      // Kettlebell
      ball(g, .072, -.36, .072, .16, 0x1c2025, { roughness: .45, metalness: .35 });
      var kbHandle = new T.Mesh(new T.TorusGeometry(.05, .012, 8, 18, Math.PI), mat(0x252b31, { roughness: .45, metalness: .35 }));
      kbHandle.position.set(-.36, .125, .16); g.add(kbHandle);
      box(g, .09, .012, .09, -.36, .008, .16, 0x20252a, { roughness: .8 });
      // Medicine ball
      var med = ball(g, .072, .22, .074, .30, 0xd46a2e, { roughness: .72 });
      var medBand = new T.Mesh(new T.TorusGeometry(.072, .008, 6, 24), mat(0x2a2f34, { roughness: .8 })); medBand.rotation.y = Math.PI / 2; medBand.position.set(.22, .074, .30); g.add(medBand);
      // Plyo box
      box(g, .16, .22, .16, .42, .11, .30, 0x2c3238, { roughness: .7, metalness: .1 });
      box(g, .166, .028, .166, .42, .212, .30, 0x9a6c3d, { roughness: .8 });
      box(g, .10, .03, .004, .42, .12, .378, 0xd7dde2, { roughness: .5 });
      // Small warm uplight + cool rim to make metal/water read.
      var gymLight = new T.PointLight(0x9fd8ff, .34, 2.4); gymLight.position.set(-.28, 1.35, .05); g.add(gymLight);
      var gymWarm = new T.PointLight(0xffb26b, .28, 2.0); gymWarm.position.set(.34, .72, .34); g.add(gymWarm);
      shadow(g, 0, 0, .40, .30, .62);
      self._gym = gym;
    });
    addGroup('bathroom', function (g) {
      var BG = root.Avatar3DBath || {};
      var GEO = BG.geometry || {};
      var TUB = GEO.tub || { cx: 0.10, cz: -0.34, outerRx: 0.88, outerRz: 0.47, innerRx: 0.80, innerRz: 0.40, rimY: 0.58, waterY: 0.415 };
      var SK = GEO.sink || { x: -1.03, z: -0.06, topY: 0.82, mirrorY: 1.48, mirrorZ: -0.752 };
      var ST = GEO.stool || { x: -0.22, z: 0.42, topY: 0.50 };
      var bath = { props: {} };
      var low = !!self._propLow, seg = low ? 28 : 44;
      var tx = TUB.cx, tz = TUB.cz, oRx = TUB.outerRx, oRz = TUB.outerRz, iRx = TUB.innerRx, iRz = TUB.innerRz;
      var rimY = 0.568, waterY = TUB.waterY || 0.415;
      var ceramic = mat(0xf2efe8, { roughness: .22, metalness: .04 });
      var ceramicInner = mat(0xe8f1f3, { roughness: .18, metalness: .05, side: T.BackSide });
      var brass = mat(0xc8ae78, { roughness: .32, metalness: .68 });
      var chrome = mat(0xcdd7de, { roughness: .2, metalness: .88 });

      // --- floor / tiled back wall (compact turntable room) ---------------
      cyl(g, 1.38, 1.41, .045, 0, -.036, 0, 0x1b2224, { roughness: .7, metalness: .12 }, 40);
      floorTextured(g, 1.36, 'bath_floor_mosaic.png', 6, 6, 0x42565a, { roughness: .42, metalness: .06 });
      var floorRim = new T.Mesh(new T.TorusGeometry(1.355, .014, 6, seg + 12), brass); floorRim.rotation.x = Math.PI / 2; floorRim.position.y = .003; g.add(floorRim);
      var wallMat = texMat('bath_wall_mosaic.png', 4.8, 4.4, 0x536c6c, { roughness: .46, metalness: .05 });
      box(g, 2.86, 2.18, .08, 0, 1.08, -.835, 0x283a3c, { roughness: .62 });
      box(g, 2.82, 2.12, .014, 0, 1.07, -.789, wallMat);
      box(g, 2.86, .11, .08, 0, .065, -.774, 0x2a3c3e, { roughness: .5 });
      box(g, 2.84, .026, .038, 0, .98, -.765, brass);
      box(g, 2.86, .042, .085, 0, 2.155, -.772, brass);
      box(g, .032, 2.14, .04, -1.405, 1.08, -.774, brass);
      box(g, .032, 2.14, .04, 1.405, 1.08, -.774, brass);
      // Soft shadows under the fixtures.
      shadow(g, tx, tz, oRx + .06, oRz + .06, .58);
      shadow(g, SK.x, SK.z, .32, .26, .42);

      // --- freestanding oval bathtub (hollow, realistic 1.76 × 0.94 m) ------
      var tubOuter = new T.Mesh(new T.CylinderGeometry(1, .94, 1, seg, 1, true), ceramic);
      tubOuter.scale.set(oRx, .54, oRz); tubOuter.position.set(tx, .32, tz); g.add(tubOuter);
      var tubInner = new T.Mesh(new T.CylinderGeometry(1, .94, 1, seg, 1, true), ceramicInner);
      tubInner.scale.set(iRx + .006, .52, iRz + .006); tubInner.position.set(tx, .31, tz); g.add(tubInner);
      var tubBottom = new T.Mesh(new T.CylinderGeometry(iRx * .94, iRx * .90, .028, seg), ceramic);
      tubBottom.scale.z = iRz / iRx; tubBottom.position.set(tx, .052, tz); g.add(tubBottom);
      // submerged anti-slip bath cushion: the bather rests on its top at y=0.110 (matches anchor floor).
      var tubCushion = new T.Mesh(new T.CylinderGeometry(iRx * .90, iRx * .86, .040, seg), mat(0xd7e7e6, { roughness: .86 }));
      tubCushion.scale.z = iRz / iRx; tubCushion.position.set(tx, .090, tz); g.add(tubCushion);
      // oval rim: uniform tube along an elliptical curve
      var rimPts = [], rimN = low ? 22 : 32;
      for (var rp = 0; rp < rimN; rp++) {
        var ra = rp / rimN * Math.PI * 2;
        rimPts.push(new T.Vector3(tx + Math.cos(ra) * (oRx - .018), rimY, tz + Math.sin(ra) * (oRz - .015)));
      }
      var rimCurve = new T.CatmullRomCurve3(rimPts, true);
      var tubRim = new T.Mesh(new T.TubeGeometry(rimCurve, low ? 36 : 56, .036, low ? 6 : 8, true), ceramic);
      g.add(tubRim);
      // subtle chrome feet under the oval shell
      [[-0.48, 0], [0.48, 0], [0, -0.27], [0, 0.27]].forEach(function (p) {
        cyl(g, .048, .055, .055, tx + p[0], .03, tz + p[1], 0x31393e, { roughness: .4, metalness: .45 }, 14);
      });
      // padded backrest cushion against the right inner wall
      var cushion = ball(g, 1, tx + .72, .52, tz, 0xd9cbb8, { roughness: .93 }, .060, .22, .24);
      cushion.rotation.z = -.28;
      var cushionStrip = ball(g, 1, tx + .682, .52, tz, 0x5f7f7d, { roughness: .9 }, .040, .12, .20);
      cushionStrip.rotation.z = -.28;
      // water surface + semi-transparent depth (cheap, no real-time simulation)
      var waterMat = new T.MeshPhysicalMaterial({ color: new T.Color(0x238fa8).convertSRGBToLinear(), transparent: true, opacity: .64,
        roughness: .07, metalness: .12, clearcoat: 1, clearcoatRoughness: .04, depthWrite: false, side: T.DoubleSide });
      var water = new T.Mesh(new T.CircleGeometry(1, seg), waterMat);
      water.rotation.x = -Math.PI / 2; water.scale.set(iRx - .018, iRz - .018, 1); water.position.set(tx, waterY, tz); water.renderOrder = 2; g.add(water);
      // foam pads near the rim edges (never over the face/hands)
      var foamMat = mat(0xfaf7ef, { roughness: .95 });
      [[-.62, -.30, .10], [-.50, .32, .085], [-.68, .02, .075], [.52, -.35, .08], [.60, .26, .07], [.18, -.40, .065]].forEach(function (f) {
        var fp = ball(g, 1, tx + f[0], waterY + .004, tz + f[1], 0, { roughness: .95 }, f[2] * 1.35, .012, f[2]);
        fp.material = foamMat;
      });
      // rim accessories: folded towel, shampoo/soap bottles
      box(g, .25, .034, .12, tx - .62, rimY + .055, tz + .385, 0xe8e0d2, { roughness: .95 });
      box(g, .25, .010, .12, tx - .62, rimY + .076, tz + .385, 0xcabfae, { roughness: .95 });
      cyl(g, .024, .028, .115, tx + .26, rimY + .060, tz - .452, 0x2c5862, { roughness: .4 }, 12);
      cyl(g, .015, .017, .036, tx + .26, rimY + .132, tz - .452, 0x20262a, { roughness: .5 }, 10);
      cyl(g, .021, .024, .095, tx + .33, rimY + .050, tz - .440, 0xd9c7a8, { roughness: .45 }, 12);
      cyl(g, .016, .016, .028, tx + .33, rimY + .108, tz - .440, 0x2a6c70, { roughness: .45 }, 10);
      // floor-mounted tub filler with curved spout and mixers (front right)
      var fx0 = tx + 1.02, fz0 = tz + .44;
      cyl(g, .052, .064, .022, fx0, .026, fz0, chrome, { roughness: .2, metalness: .85 }, 18);
      cylBetween(g, fx0, .035, fz0, fx0, .80, fz0, .018, chrome, null, 12);
      cylBetween(g, fx0, .80, fz0, fx0 - .07, .86, fz0 - .06, .017, chrome, null, 12);
      cylBetween(g, fx0 - .07, .86, fz0 - .06, fx0 - .16, .84, fz0 - .14, .016, chrome, null, 10);
      cylBetween(g, fx0 - .16, .84, fz0 - .14, fx0 - .17, .77, fz0 - .15, .014, chrome, null, 10);
      cylBetween(g, fx0 - .045, .62, fz0, fx0 + .045, .62, fz0, .011, chrome, null, 10);
      [-.058, .058].forEach(function (dx) { cyl(g, .018, .020, .032, fx0 + dx, .62, fz0, 0x8f9aa3, { roughness: .3, metalness: .7 }, 10); });

      // --- washstand, mirror and sconces (left) ----------------------------
      var sx = SK.x, sz = SK.z;
      cyl(g, .15, .215, .70, sx, .35, sz, 0xf1efe9, { roughness: .28 }, 22);
      var basin = new T.Mesh(new T.CylinderGeometry(.275, .205, .145, 24), mat(0xf3f1eb, { roughness: .24 })); basin.scale.z = .80; basin.position.set(sx, .772, sz); g.add(basin);
      var basinIn = new T.Mesh(new T.CylinderGeometry(.235, .155, .05, 24), mat(0xa8c5c8, { roughness: .18, metalness: .25 })); basinIn.scale.z = .78; basinIn.position.set(sx, .827, sz); g.add(basinIn);
      var basinWater = new T.Mesh(new T.CylinderGeometry(.195, .165, .012, 22), new T.MeshPhysicalMaterial({ color: 0x6cc0d0, transparent: true, opacity: .42, roughness: .08, depthWrite: false }));
      basinWater.scale.z = .78; basinWater.position.set(sx, .845, sz); g.add(basinWater);
      var basinRim = new T.Mesh(new T.TorusGeometry(.268, .022, 8, 32), ceramic); basinRim.rotation.x = Math.PI / 2; basinRim.scale.set(1, .80, 1); basinRim.position.set(sx, .846, sz); g.add(basinRim);
      // faucet (chrome gooseneck) at the wall side of the basin
      cylBetween(g, sx, .84, sz - .18, sx, 1.01, sz - .18, .013, chrome, null, 10);
      cylBetween(g, sx, 1.01, sz - .18, sx, 1.035, sz - .10, .012, chrome, null, 10);
      cylBetween(g, sx, 1.035, sz - .10, sx, 1.01, sz - .02, .012, chrome, null, 10);
      cylBetween(g, sx - .05, .86, sz - .18, sx + .05, .86, sz - .18, .010, chrome, null, 8);
      box(g, .052, .018, .028, sx, .878, sz - .16, chrome, { metalness: .85, roughness: .22 });
      // soap bottle, tumbler and hand towel on the basin edge
      cyl(g, .022, .026, .105, sx + .20, .922, sz - .02, 0xb57946, { roughness: .42, metalness: .1 }, 12);
      cyl(g, .013, .015, .030, sx + .20, .988, sz - .02, 0x242a2e, { roughness: .5 }, 10);
      cyl(g, .034, .029, .095, sx - .205, .910, sz + .035, 0xd6e0df, { roughness: .35 }, 12);
      box(g, .11, .028, .065, sx - .215, .872, sz - .055, 0xe7dfd1, { roughness: .95 });
      // mirror with baked reflection texture + narrow brass frame
      var mirrorTex = canvasTex(192, 256, function (cx, w, h) {
        var mg = cx.createLinearGradient(0, 0, w, h);
        mg.addColorStop(0, '#bfd8de'); mg.addColorStop(.38, '#7ea8b4'); mg.addColorStop(.62, '#4e7787'); mg.addColorStop(1, '#283f4c');
        cx.fillStyle = mg; cx.fillRect(0, 0, w, h);
        cx.fillStyle = 'rgba(255,255,255,.22)';
        cx.beginPath(); cx.moveTo(w * .05, 0); cx.lineTo(w * .42, 0); cx.lineTo(w * .10, h); cx.lineTo(0, h); cx.fill();
        cx.fillStyle = 'rgba(255,225,190,.24)'; cx.fillRect(w * .58, h * .12, w * .16, h * .55);
        cx.fillStyle = 'rgba(20,34,42,.22)'; cx.fillRect(0, h * .78, w, h * .22);
        cx.fillStyle = 'rgba(255,255,255,.12)'; cx.fillRect(w * .12, h * .04, w * .04, h * .92);
      });
      box(g, .64, .88, .036, sx, 1.47, -.777, 0x1f2c30, { roughness: .5 });
      box(g, .625, .865, .030, sx, 1.47, -.772, brass, { metalness: .62, roughness: .34 });
      var mirrorMat = new T.MeshStandardMaterial({ color: new T.Color(0xffffff).convertSRGBToLinear(), map: mirrorTex,
        roughness: .10, metalness: .32, emissive: new T.Color(0x2d4653).convertSRGBToLinear(), emissiveIntensity: .32 });
      box(g, .555, .795, .012, sx, 1.47, -.753, mirrorMat);
      // two warm sconce tubes on either side of the mirror
      [-.40, .40].forEach(function (dx) {
        cyl(g, .018, .018, .20, sx + dx, 1.54, -.755, 0xffe2b5, { emissive: 0xffc57a, emissiveIntensity: .95, roughness: .55 }, 12);
        box(g, .055, .018, .03, sx + dx, 1.66, -.767, brass);
        box(g, .055, .018, .03, sx + dx, 1.42, -.767, brass);
      });
      // small olive/eucalyptus plant in a ceramic vase (front left corner)
      var vx = -1.25, vz = -.55;
      cyl(g, .075, .060, .22, vx, .11, vz, 0xd8d2c6, { roughness: .55 }, 18);
      cyl(g, .013, .018, .32, vx, .36, vz, 0x6d5a48, { roughness: .9 }, 8);
      for (var li = 0; li < 7; li++) {
        var la = li * .92, lr = .07 + (li % 3) * .035;
        var lf = ball(g, 1, vx + Math.cos(la) * lr, .39 + (li % 4) * .055, vz + Math.sin(la) * lr * .7, 0x738c77, { roughness: .86 }, .060, .022, .034);
        lf.rotation.y = la; lf.rotation.z = .25 * (li % 2 ? 1 : -1);
      }

      // --- padded bath stool + folded towels on wall rail ------------------
      var stoolTop = cyl(g, .255, .265, .075, ST.x, .463, ST.z, 0x6a8582, { roughness: .88 }, 24);
      var stoolSeam = new T.Mesh(new T.TorusGeometry(.255, .008, 6, 24), mat(0x4f6866, { roughness: .85 })); stoolSeam.rotation.x = Math.PI / 2; stoolSeam.position.set(ST.x, .49, ST.z); g.add(stoolSeam);
      [[-.16, .13], [.16, .13], [0, -.17]].forEach(function (p) {
        cylBetween(g, ST.x + p[0], .43, ST.z + p[1], ST.x + p[0] * .82, .015, ST.z + p[1] * .82, .019, 0xb08f63, { roughness: .45, metalness: .25 }, 10);
      });
      cylBetween(g, .60, 1.86, -.758, 1.34, 1.86, -.758, .012, brass, null, 10);
      box(g, .17, .42, .028, .82, 1.63, -.735, 0xe9e2d6, { roughness: .95 });
      box(g, .17, .030, .032, .82, 1.78, -.730, 0xcbbca8, { roughness: .95 });
      box(g, .155, .35, .028, 1.07, 1.67, -.735, 0x9db6a7, { roughness: .95 });
      box(g, .155, .030, .032, 1.07, 1.80, -.730, 0x7e9889, { roughness: .95 });
      // bath mat in front of the tub
      box(g, .78, .014, .24, .30, .017, .50, 0xd7cfc0, { roughness: .96 });
      box(g, .69, .003, .18, .30, .026, .50, 0xc4b7a3, { roughness: .96 });
      // subtle wall picture + hanger hook on far right
      box(g, .38, .50, .026, 1.10, 1.53, -.771, 0x1d2a2d, { roughness: .5 });
      box(g, .34, .46, .012, 1.10, 1.53, -.755, mat(0x557b7a, { roughness: .55 }));
      box(g, .30, .06, .006, 1.10, 1.38, -.747, 0xdfcfb8, { roughness: .7 });

      // --- v74 WC: ceramic toilet on the right wall, seat/lid, flush, paper ---
      var WC = GEO.wc || { x: 1.00, z: 0.80, seatY: 0.44 };
      var wcx = WC.x, wcz = WC.z, wcy = WC.seatY || 0.44;
      var wcCeramic = mat(0xf4f2ec, { roughness: .20, metalness: .04 });
      var wcSeat = mat(0xfbfbf7, { roughness: .32, metalness: .02 });
      var wcDark = mat(0x242c31, { roughness: .55 });
      shadow(g, Math.min(1.06, wcx + 0.02), wcz, .30, .34, .26);
      // pedestal foot and rounded bowl
      var wcBase = new T.Mesh(new T.CylinderGeometry(.135, .165, .30, 22), wcCeramic);
      wcBase.scale.z = 1.16; wcBase.position.set(wcx + .06, .165, wcz); g.add(wcBase);
      var wcBowl = new T.Mesh(new T.CylinderGeometry(.195, .135, .22, 26), wcCeramic);
      wcBowl.scale.z = 1.16; wcBowl.position.set(wcx + .02, .36, wcz); g.add(wcBowl);
      // bowl rim, dark opening and seat ring
      var wcRim = new T.Mesh(new T.TorusGeometry(.175, .040, 8, 30), wcCeramic);
      wcRim.rotation.x = Math.PI / 2; wcRim.scale.set(1.0, 1.16, 1.0); wcRim.position.set(wcx + .01, wcy - .025, wcz); g.add(wcRim);
      var wcHole = new T.Mesh(new T.CylinderGeometry(.105, .085, .012, 22), wcDark);
      wcHole.scale.z = 1.22; wcHole.position.set(wcx + .01, wcy - .022, wcz); g.add(wcHole);
      var wcSeatRing = new T.Mesh(new T.TorusGeometry(.165, .030, 7, 30), wcSeat);
      wcSeatRing.rotation.x = Math.PI / 2; wcSeatRing.scale.set(1.0, 1.20, 1.0); wcSeatRing.position.set(wcx + .01, wcy + .012, wcz); g.add(wcSeatRing);
      // cistern against the right wall with lid and dual flush buttons
      var wcTankX = WC.tankX || (WC.backX - .09) || 1.29;
      box(g, .17, .40, .44, wcTankX, .625, wcz, wcCeramic, { roughness: .20 });
      box(g, .19, .030, .46, wcTankX, .840, wcz, wcSeat, { roughness: .26 });
      box(g, .015, .012, .40, wcTankX - .088, .82, wcz, wcCeramic, { roughness: .22 });
      [wcz - .045, wcz + .045].forEach(function (fz, fi) {
        var fb = new T.Mesh(new T.CylinderGeometry(.026, .026, .012, 16), chrome);
        fb.position.set(wcTankX, .861, fz); g.add(fb);
        var mark = box(g, .014, .006, .022, wcTankX, .868, fz, 0xb9c3ca, { roughness: .25, metalness: .7 });
      });
      // raised lid resting against the cistern + hinges
      var wcLid = box(g, .030, .39, .37, wcTankX - .145, .655, wcz, wcSeat, { roughness: .30 });
      wcLid.rotation.z = -0.10;
      [wcz - .115, wcz + .115].forEach(function (hz) {
        var hg = box(g, .055, .026, .034, wcx + .155, wcy - .002, hz, chrome, { metalness: .86, roughness: .22 });
      });
      // wall-mounted toilet-paper holder with roll and hanging sheet
      box(g, .020, .13, .045, 1.392, .605 + .145, 1.10, chrome, { metalness: .86, roughness: .22 });
      box(g, .10, .018, .030, 1.335, .765, 1.10, chrome, { metalness: .86, roughness: .22 });
      var wcRoll = new T.Mesh(new T.CylinderGeometry(.058, .058, .105, 20), mat(0xf7f5ee, { roughness: .78 }));
      wcRoll.rotation.x = Math.PI / 2; wcRoll.position.set(1.305, .745, 1.10); g.add(wcRoll);
      var wcRollCore = new T.Mesh(new T.CylinderGeometry(.020, .020, .109, 14), mat(0xb89a76, { roughness: .8 }));
      wcRollCore.rotation.x = Math.PI / 2; wcRollCore.position.set(1.305, .745, 1.10); g.add(wcRollCore);
      var wcSheet = box(g, .008, .17, .095, 1.305, .655, 1.155, 0xfaf8f2, { roughness: .86 });
      wcSheet.rotation.x = 0.06;

      // --- cheap animated bath FX: steam, ripples, bubbles ----------------
      var fx = new T.Group(); fx.visible = false; g.add(fx);
      var radial = function (size, inner, mid, outer) {
        var c = document.createElement('canvas'); c.width = c.height = size; var cx = c.getContext('2d');
        var gr = cx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
        gr.addColorStop(0, inner); gr.addColorStop(.55, mid); gr.addColorStop(1, outer); cx.fillStyle = gr; cx.fillRect(0, 0, size, size);
        return new T.CanvasTexture(c);
      };
      var stex = radial(64, 'rgba(255,255,255,.58)', 'rgba(255,255,255,.20)', 'rgba(255,255,255,0)');
      var SC = low ? 46 : 72, spos = new Float32Array(SC * 3);
      for (var bi = 0; bi < SC; bi++) {
        spos[bi * 3] = tx + (Math.random() - .5) * (oRx * 1.35);
        spos[bi * 3 + 1] = waterY + Math.random() * 1.10;
        spos[bi * 3 + 2] = tz + (Math.random() - .5) * (oRz * 1.45);
      }
      var sgeo = new T.BufferGeometry(); sgeo.setAttribute('position', new T.BufferAttribute(spos, 3));
      var steam = new T.Points(sgeo, new T.PointsMaterial({ map: stex, color: 0xffffff, size: .52, transparent: true, opacity: .24, depthWrite: false }));
      fx.add(steam);
      var ripples = new T.Group(); fx.add(ripples);
      var ringGeo = new T.TorusGeometry(1, .014, 5, low ? 22 : 32);
      for (var ri = 0; ri < 3; ri++) {
        var rm = new T.MeshBasicMaterial({ color: 0xe6fbff, transparent: true, opacity: .55, depthWrite: false });
        var ring = new T.Mesh(ringGeo, rm); ring.rotation.x = Math.PI / 2; ring.position.set(tx, waterY + .010, tz); ring.renderOrder = 4;
        ring.userData.phase = ri / 3; ring.userData.rx = iRx - .09; ring.userData.rz = iRz - .08; ripples.add(ring);
      }
      var bubbles = new T.Group(); fx.add(bubbles);
      var bubMat = new T.MeshStandardMaterial({ color: 0xffffff, transparent: true, opacity: .55, roughness: .08, metalness: 0, depthWrite: false });
      for (var bj = 0; bj < (low ? 8 : 12); bj++) {
        var ba = bj * 2.4, br = .42 + (bj % 3) * .11;
        var bx = tx + Math.cos(ba) * (iRx - .16) * br, bz = tz + Math.sin(ba) * (iRz - .10) * br;
        var bub = new T.Mesh(new T.SphereGeometry(.011 + (bj % 3) * .003, 6, 5), bubMat);
        bub.position.set(bx, waterY + .02, bz);
        bub.userData.phase = (bj * .173) % 1; bub.userData.bx = bx; bub.userData.bz = bz; bubbles.add(bub);
      }
      // lighting: warm mirror glow + cool water bounce
      var warm = new T.PointLight(0xffd3a2, .48, 3.8); warm.position.set(-.65, 1.62, -.05); g.add(warm);
      var cool = new T.PointLight(0x8ed8ee, .30, 2.8); cool.position.set(.28, .72, .18); g.add(cool);
      bath.waterMat = waterMat; bath.water = water; bath.steam = steam; bath.ripples = ripples; bath.bubbles = bubbles;
      bath.geom = GEO; bath.tubX = tx; bath.tubZ = tz; bath.waterY = waterY; bath.rimY = rimY;
      self._bath = bath; self.bathFx = fx; self._bathGroup = g;
      g.userData.surfaces = {
        tub_rim: { x: tx + .78, y: rimY + .06, z: tz + .26 },
        sink_rim: { x: sx + .18, y: .86, z: sz }
      };
    });

    addGroup('kitchen', function (g) {
      var SC = (root.__MATEO_SCENE_CONST && root.__MATEO_SCENE_CONST.kitchen && root.__MATEO_SCENE_CONST.kitchen.geometry) || {};
      var IS = SC.island || { x: -0.80, z: 0.03, w: 2.85, d: 0.78, topY: 0.955 };
      var TOP = IS.topY || 0.955, FY = SC.floorY || 0.0155;
      var low = self._propLow;
      var wood = 0x6b4a35, woodDark = 0x3b2a21, teal = 0x315854, tealLt = 0x3f6a64, stone = 0xe7e0d2;
      var brass = 0xc8ae78, chrome = 0xcdd7de, steel = 0xb7c2c9, black = 0x181c20;
      var stoneOpt = { roughness: .30, metalness: .04 }, woodOpt = { roughness: .62, metalness: .03 };
      var metalOpt = { roughness: .26, metalness: .78 };
      var DH = TOP - 0.955;
      // --- floor, warm wood room & dusk window -----------------------------
      bx(g, 6.9, .031, 3.26, 0.65, 0, -0.165, 0x5d4333, { roughness: .72 });
      for (var plank = -2; plank <= 4; plank++) bx(g, .012, .002, 3.18, plank * 1.02, FY + .001, -0.165, 0x3f2c22, { roughness: .8 });
      bx(g, 2.25, .014, 1.52, 1.85, FY + .007, 0.14, 0x8d7b6a, { roughness: .95 });
      bx(g, 2.05, .003, 1.32, 1.85, FY + .0155, 0.14, 0xa99786, { roughness: .95 });
      bx(g, 1.05, .012, .62, -0.05, FY + .006, 0.75, 0x8c7c69, { roughness: .95 });
      bx(g, 1.56, .018, 1.26, 3.25, FY + .009, -0.52, 0x365b59, { roughness: .95 });
      bx(g, 1.32, .004, 1.02, 3.25, FY + .019, -0.52, 0xb88b63, { roughness: .96 });
      // back wall, panel trim and big dusk panorama window
      bx(g, 6.95, 2.62, .08, 0.65, 1.31, -1.82, 0x2b2420, { roughness: .86 });
      bx(g, 6.95, .10, .10, 0.65, 2.60, -1.81, 0x3c3029, { roughness: .7 });
      bx(g, 6.95, .09, .10, 0.65, FY + .045, -1.77, 0x43332b, { roughness: .65 });
      for (var slat = -2; slat <= 0; slat++) bx(g, .07, 2.4, .03, slat * .52 - 0.3, 1.3, -1.77, woodDark, { roughness: .85 });
      var winPane = new T.Mesh(new T.PlaneGeometry(2.72, 1.34), new T.MeshBasicMaterial({ map: duskWindowTexture(), toneMapped: false }));
      winPane.position.set(2.34, 1.60, -1.762); g.add(winPane);
      bx(g, 2.82, .05, .07, 2.34, 2.285, -1.755, woodDark);
      bx(g, 2.82, .05, .07, 2.34, .915, -1.755, woodDark);
      [0.955, 1.648, 3.032, 3.725].forEach(function (x) { bx(g, .05, 1.40, .07, x, 1.60, -1.755, woodDark); });
      bx(g, 2.42, .035, .05, 2.34, 1.60, -1.755, woodDark);
      // --- back kitchen run (cabinets, oven/stove, hood, fridge, coffee) ---
      var RUNC_H = TOP - .045 - FY, RUNC_CY = FY + RUNC_H / 2;
      bx(g, 3.06, RUNC_H, .58, -0.80, RUNC_CY, -1.45, teal, { roughness: .52 });
      for (var cd = 0; cd < 5; cd++) {
        var cx = -2.05 + cd * .59;
        bx(g, .54, RUNC_H - .12, .026, cx, FY + .055 + (RUNC_H - .12) / 2, -1.148, tealLt, { roughness: .58 });
        bx(g, .18, .018, .035, cx, TOP - .18, -1.12, brass, metalOpt);
        bx(g, .016, .16, .03, cx + .21, RUNC_CY, -1.125, brass, metalOpt);
      }
      bx(g, 3.12, .045, .64, -0.80, TOP - .0225, -1.43, stone, stoneOpt);
      bx(g, 3.06, .52, .026, -0.80, TOP + .30, -1.752, 0x9daea8, { roughness: .38 });
      bx(g, 3.06, .018, .034, -0.80, TOP + .55, -1.735, brass, metalOpt);
      // back wall oven + cooktop + extractor hood
      bx(g, .61, .58, .035, -0.55, TOP - .27, -1.122, 0x111519, { roughness: .16, metalness: .5 });
      bx(g, .54, .022, .026, -0.55, TOP - .10, -1.095, chrome, metalOpt);
      for (var kn = -1; kn <= 1; kn++) {
        var knob = cyl(g, .018, .018, .022, -0.55 + kn * .11, TOP - .055, -1.09, steel, metalOpt, 12);
        knob.rotation.x = Math.PI / 2;
      }
      bx(g, .62, .048, .02, -0.55, TOP - .55, -1.10, 0x24292e, { roughness: .4, metalness: .3 });
      bx(g, .66, .014, .52, -0.55, TOP + .006, -1.43, 0x12161a, { roughness: .24, metalness: .35 });
      [[-0.70, -1.53], [-0.40, -1.53], [-0.70, -1.31], [-0.40, -1.31]].forEach(function (bp) {
        var ring = new T.Mesh(new T.TorusGeometry(.065, .006, 5, 18), sharedMat(0x2b3238, metalOpt));
        ring.rotation.x = Math.PI / 2; ring.position.set(bp[0], TOP + .015, bp[1]); g.add(ring);
      });
      // frying pan on the range
      cyl(g, .128, .120, .034, -0.55, TOP + .028, -1.42, 0x22282d, { roughness: .36, metalness: .55 }, 20);
      bx(g, .026, .022, .23, -0.55, TOP + .036, -1.25, 0x5a3826, { roughness: .5 });
      cyl(g, .035, .045, .012, -0.55, TOP + .048, -1.42, 0x8a5a36, { roughness: .5 }, 14);
      bx(g, .68, .16, .42, -0.55, 1.98, -1.54, steel, metalOpt);
      bx(g, .30, .55, .24, -0.55, 2.33, -1.62, steel, metalOpt);
      bx(g, .50, .022, .26, -0.55, 1.895, -1.50, 0xfff0cf, { emissive: 0xffcf87, emissiveIntensity: .55, roughness: .5 });
      // upper cabinets, under-cabinet glow, shelf items
      bx(g, 2.12, .72, .34, -0.45, 1.73, -1.64, wood, woodOpt);
      for (var ud = 0; ud < 3; ud++) {
        bx(g, .66, .62, .02, -1.16 + ud * .71, 1.73, -1.46, 0x7d5a42, woodOpt);
        bx(g, .022, .14, .028, -0.86 + ud * .71, 1.73, -1.435, brass, metalOpt);
      }
      bx(g, 2.06, .018, .06, -0.45, 1.365, -1.47, 0xffe7be, { emissive: 0xffcf8a, emissiveIntensity: .8, roughness: .5 });
      // fridge
      bx(g, .72, 1.95, .66, 0.86, FY + .975, -1.42, 0xb4bec5, { roughness: .30, metalness: .58 });
      bx(g, .70, .012, .66, 0.86, FY + 1.32, -1.42, 0x7b878f, { roughness: .35, metalness: .5 });
      [0.58, 0.61].forEach(function (x) { bx(g, .025, .82, .035, x, FY + .78, -1.075, 0x9aa5ad, metalOpt); });
      bx(g, .025, .025, .035, 0.595, FY + 1.72, -1.075, chrome, metalOpt);
      [[0.72, 1.54, 0xd9735f], [0.90, 1.66, 0xe8c66b], [1.02, 1.48, 0x6ea7b5]].forEach(function (m) {
        bx(g, .07, .07, .012, m[0], FY + m[1], -1.086, m[2], { roughness: .7 });
      });
      // coffee machine, cup, kettle, utensil crock, jars, canisters
      bx(g, .24, .31, .25, 0.08, TOP + .155, -1.42, 0x24282c, { roughness: .38, metalness: .32 });
      bx(g, .22, .035, .23, 0.08, TOP + .325, -1.42, 0x3c4348, { roughness: .35, metalness: .35 });
      bx(g, .15, .07, .012, 0.08, TOP + .245, -1.29, 0x0f171b, { roughness: .3 });
      bx(g, .105, .036, .008, 0.08, TOP + .248, -1.282, 0x78d4e6, { emissive: 0x35a9cc, emissiveIntensity: .85, roughness: .4 });
      bx(g, .23, .028, .18, 0.08, TOP + .014, -1.31, 0x8f9aa2, metalOpt);
      cyl(g, .035, .030, .068, 0.08, TOP + .048, -1.265, 0xf1ece2, { roughness: .35 }, 14);
      cyl(g, .029, .028, .006, 0.08, TOP + .083, -1.265, 0x4a2e20, { roughness: .35 }, 14);
      cyl(g, .074, .082, .115, -1.30, TOP + .058, -1.42, steel, metalOpt, 18);
      cyl(g, .030, .056, .04, -1.30, TOP + .132, -1.42, 0x8f9aa2, metalOpt, 14);
      bx(g, .13, .02, .025, -1.30, TOP + .145, -1.42, 0x23292d, { roughness: .5 });
      cylBetween(g, -1.30, TOP + .10, -1.49, -1.25, TOP + .13, -1.52, .018, steel, metalOpt, 10);
      cyl(g, .064, .055, .13, -2.17, TOP + .066, -1.38, 0xd9d0c0, { roughness: .5 }, 16);
      [-0.035, 0, 0.04].forEach(function (dx, i) { cylBetween(g, -2.17 + dx, TOP + .10, -1.38, -2.17 + dx * 1.6, TOP + .19 + i * .02, -1.39, .008, 0x4a3527, { roughness: .55 }, 6); });
      [[-2.34, .18, 0xd7b487], [-2.21, .14, 0xc47d54], [-2.08, .17, 0x7e9b77]].forEach(function (j) {
        cyl(g, .050, .055, j[1], j[0], TOP + j[1] / 2 + .005, -1.59, 0xdde5e2, { roughness: .2, metalness: .05, transparent: true, opacity: .82 }, 14);
        cyl(g, .041, .041, j[1] * .55, j[0], TOP + j[1] * .28 + .008, -1.59, j[2], { roughness: .7 }, 12);
        cyl(g, .052, .052, .018, j[0], TOP + j[1] + .012, -1.59, brass, metalOpt, 14);
      });
      // --- island (base, stone top, sink, faucet, dishes, cook pot, board, bowl)
      var ISL_H = TOP - .05 - FY, ISL_CY = FY + ISL_H / 2;
      bx(g, 2.85, ISL_H, .68, -0.80, ISL_CY, 0.03, 0x2d4a47, { roughness: .52 });
      [-1.83, -1.08, -0.33, 0.42].forEach(function (x) {
        bx(g, .64, ISL_H - .14, .024, x, FY + .06 + (ISL_H - .14) / 2, 0.382, 0x385d58, { roughness: .56 });
        bx(g, .21, .018, .032, x, TOP - .19, 0.404, brass, metalOpt);
      });
      bx(g, 2.96, .05, .80, -0.80, TOP - .025, 0.03, stone, stoneOpt);
      // sink inset and faucet
      bx(g, .60, .014, .38, -1.85, TOP + .002, -0.225, 0x9ba8af, metalOpt);
      bx(g, .51, .006, .29, -1.85, TOP + .011, -0.225, 0x223339, { roughness: .35, metalness: .4 });
      bx(g, .44, .002, .22, -1.85, TOP + .015, -0.225, 0x4a8a93, { roughness: .08, metalness: .2 });
      cyl(g, .024, .030, .045, -2.14, TOP + .024, -0.225, chrome, metalOpt, 14);
      cylBetween(g, -2.14, TOP + .03, -0.225, -2.14, TOP + .36, -0.225, .017, chrome, metalOpt, 12);
      cylBetween(g, -2.14, TOP + .36, -0.225, -2.07, TOP + .415, -0.225, .016, chrome, metalOpt, 12);
      cylBetween(g, -2.07, TOP + .415, -0.225, -1.99, TOP + .37, -0.225, .015, chrome, metalOpt, 12);
      cylBetween(g, -1.99, TOP + .37, -0.225, -1.97, TOP + .28, -0.225, .014, chrome, metalOpt, 12);
      cylBetween(g, -2.19, TOP + .10, -0.225, -2.09, TOP + .10, -0.225, .011, brass, metalOpt, 10);
      // dish rack with upright plates
      bx(g, .36, .022, .26, -1.40, TOP + .012, -0.25, wood, woodOpt);
      [-1.47, -1.39, -1.31].forEach(function (x) {
        var pl = cyl(g, .088, .088, .011, x, TOP + .105, -0.25, 0xf3efe7, { roughness: .35 }, 20);
        pl.rotation.x = Math.PI / 2;
      });
      bx(g, .10, .07, .07, -1.62, TOP + .038, -0.30, 0x6b8794, { roughness: .6 });
      // induction plate + pot on island cook station
      bx(g, .50, .008, .36, -0.05, TOP + .005, -0.225, 0x181c20, { roughness: .34, metalness: .3 });
      cyl(g, .128, .118, .14, -0.05, TOP + .078, -0.225, steel, metalOpt, 22);
      cyl(g, .112, .112, .010, -0.05, TOP + .150, -0.225, 0x9a633c, { roughness: .35 }, 22);
      [-1, 1].forEach(function (sx) { bx(g, .035, .022, .075, -0.05 + sx * .15, TOP + .10, -0.225, 0x3a4045, metalOpt); });
      cyl(g, .10, .10, .012, 0.22, TOP + .045, -0.095, 0x2a3035, { roughness: .3, metalness: .5 }, 18);
      // cutting board, vegetables, knife block
      bx(g, .42, .024, .28, -0.56, TOP + .012, -0.20, 0x9d6f45, { roughness: .62 }, .07);
      ball(g, .034, -0.61, TOP + .046, -0.22, 0xc54e3f, { roughness: .5 });
      ball(g, .030, -0.53, TOP + .044, -0.17, 0x7f9c4d, { roughness: .55 }, 1.2, .8, 1.2);
      bx(g, .11, .012, .035, -0.48, TOP + .032, -0.25, 0xd7a65b, { roughness: .65 });
      bx(g, .12, .055, .07, 0.10, TOP + .038, -0.33, 0x4e3a2e, { roughness: .5 });
      [-0.035, 0, 0.035].forEach(function (dx) { bx(g, .012, .11, .02, 0.10 + dx, TOP + .10, -0.33, 0xbfc7cc, metalOpt); });
      // mixing bowl with ingredients on island
      cyl(g, .112, .078, .092, 0.36, TOP + .052, -0.18, 0xeee8dc, { roughness: .3 }, 22);
      cyl(g, .094, .074, .014, 0.36, TOP + .078, -0.18, 0xd9bd8a, { roughness: .6 }, 20);
      cylBetween(g, 0.36, TOP + .07, -0.18, 0.31, TOP + .19, -0.24, .011, wood, woodOpt, 8);
      [[0.50, -0.17, 0xc45a43], [0.55, -0.10, 0xb8a14a]].forEach(function (f) { ball(g, .036, f[0], TOP + .038, f[1], f[2], { roughness: .5 }); });
      // island herb pot, cloth stack, juicer
      cyl(g, .055, .045, .10, -1.05, TOP + .05, -0.12, 0xd9d1c3, { roughness: .5 }, 14);
      for (var hl = 0; hl < 4; hl++) ball(g, .045, -1.05 + Math.cos(hl * 1.6) * .035, TOP + .14 + (hl % 2) * .025, -0.12 + Math.sin(hl * 1.6) * .03, 0x5b865d, { roughness: .8 }, .8, 1.2, .8);
      bx(g, .18, .022, .13, -0.95, TOP + .013, -0.30, 0xd8c9b4, { roughness: .95 });
      bx(g, .18, .020, .13, -0.95, TOP + .034, -0.30, 0x9cb6ac, { roughness: .95 });
      // bar stool at island end
      var STY = (SC.islandStool && SC.islandStool.seatY) || 0.528, STX = (SC.islandStool && SC.islandStool.x != null) ? SC.islandStool.x : 0.35, STZ = (SC.islandStool && SC.islandStool.z != null) ? SC.islandStool.z : 0.80;
      cyl(g, .18, .185, .06, STX, STY - .03, STZ, 0x3f6d66, { roughness: .72 }, 22);
      cyl(g, .165, .165, .022, STX, STY - .062, STZ, woodDark, { roughness: .6 }, 20);
      [[-.13, -.12], [.13, -.12], [-.13, .12], [.13, .12]].forEach(function (p) {
        cylBetween(g, STX + p[0], STY - .06, STZ + p[1], STX + p[0] * 1.15, FY, STZ + p[1] * 1.15, .015, woodDark, { roughness: .55 }, 8);
      });
      var footRing = new T.Mesh(new T.TorusGeometry(.145, .009, 5, 18), sharedMat(brass, metalOpt));
      footRing.rotation.x = Math.PI / 2; footRing.position.set(STX, .19, STZ); g.add(footRing);
      // --- dining table, two chairs, place settings, teapot & fruit bowl ----
      var DT = 0.757, TZ = 0.38, DX = 2.02, DW = 1.04;
      bx(g, DW, .034, .80, DX, DT - .017, TZ, wood, woodOpt);
      bx(g, DW - .10, .07, .05, DX, DT - .065, TZ, 0x4f382b, woodOpt);
      [[DX - DW / 2 + .09, TZ - .30], [DX + DW / 2 - .09, TZ - .30],
       [DX - DW / 2 + .09, TZ + .30], [DX + DW / 2 - .09, TZ + .30]].forEach(function (p) {
        bx(g, .06, DT - FY, .06, p[0], FY + (DT - FY) / 2, p[1], 0x4b3428, woodOpt);
      });
      bx(g, .36, .008, .86, DX, DT + .004, TZ, 0x8b5d52, { roughness: .94 });
      [DX - .30, DX + .30].forEach(function (cx) {
        var pz = TZ - .21;
        cyl(g, .105, .105, .012, cx, DT + .006, pz, 0xf4f0e8, { roughness: .32 }, 20);
        cyl(g, .076, .076, .004, cx, DT + .014, pz, 0xe7e1d5, { roughness: .4 }, 16);
        bx(g, .014, .006, .16, cx - .14, DT + .003, pz, 0xc6ced4, metalOpt);
        bx(g, .014, .006, .16, cx + .14, DT + .003, pz, 0xc6ced4, metalOpt);
        cyl(g, .034, .028, .095, cx + .155, DT + .048, pz + .10, 0xd9e7ea, { roughness: .12, metalness: .04, transparent: true, opacity: .42 }, 14);
      });
      // teapot, cup and fruit bowl in the table centre
      var TCZ = TZ + .02;
      ball(g, .085, DX + .02, DT + .085, TCZ, 0xeee8dc, { roughness: .3 }, 1.15, .9, 1.15);
      cyl(g, .040, .054, .035, DX + .02, DT + .172, TCZ, 0xd9d2c5, { roughness: .35 }, 14);
      ball(g, .016, DX + .02, DT + .20, TCZ, brass, metalOpt);
      cylBetween(g, DX + .11, DT + .11, TCZ, DX + .19, DT + .17, TCZ, .022, 0xeee8dc, { roughness: .3 }, 10);
      var th = new T.Mesh(new T.TorusGeometry(.062, .013, 6, 18), sharedMat(0xeee8dc, { roughness: .32 }));
      th.position.set(DX - .08, DT + .095, TCZ); g.add(th);
      cyl(g, .045, .040, .055, DX - .27, DT + .028, TCZ + .14, 0xf2ede4, { roughness: .33 }, 14);
      cyl(g, .105, .072, .048, DX + .31, DT + .024, TCZ + .14, 0xd6c4ad, { roughness: .45 }, 18);
      [[DX + .26, TCZ + .18, 0xb54c3d], [DX + .34, TCZ + .19, 0xc98545], [DX + .30, TCZ + .11, 0x9aa34a]].forEach(function (f) { ball(g, .036, f[0], DT + .068, f[1], f[2], { roughness: .5 }); });
      cyl(g, .028, .035, .10, DX + .03, DT + .05, TCZ + .26, 0xe4ddd1, { roughness: .4 }, 12);
      ball(g, .038, DX + .03, DT + .13, TCZ + .26, 0x6c9470, { roughness: .8 }, .9, .8, .9);
      // two wooden chairs with teal seat pads (backrests on the far side)
      self._kitchenChairSeats = [];
      var CHAIR_Z = -0.50;
      [DX - .30, DX + .30].forEach(function (cx) {
        var sb = bx(g, .44, .058, .43, cx, 0.451, CHAIR_Z, wood, woodOpt); sb.userData.keep = true;
        var sp = bx(g, .40, .03, .39, cx, 0.495, CHAIR_Z, 0x3d6660, { roughness: .78 }); sp.userData.keep = true;
        self._kitchenChairSeats.push({ x: cx, parts: [{ m: sb, y: 0.451 }, { m: sp, y: 0.495 }] });
        [[-.18, -.19], [.18, -.19], [-.18, .19], [.18, .19]].forEach(function (p) {
          bx(g, .045, .48, .045, cx + p[0], .24, CHAIR_Z + p[1], 0x4d3629, woodOpt);
        });
        bx(g, .045, .52, .05, cx - .19, 0.74, CHAIR_Z - .21, 0x4d3629, woodOpt);
        bx(g, .045, .52, .05, cx + .19, 0.74, CHAIR_Z - .21, 0x4d3629, woodOpt);
        bx(g, .38, .42, .035, cx, 0.76, CHAIR_Z - .215, 0x573d2e, woodOpt);
        bx(g, .32, .30, .018, cx, 0.76, CHAIR_Z - .192, 0x3a5f5a, { roughness: .8 });
        bx(g, .38, .045, .04, cx, .955, CHAIR_Z - .21, 0x4f382b, woodOpt);
      });
      // --- breakfast nook: cushions, fruit tray, lamp & plant ---------------
      [[2.76, 0x3d6660], [3.24, 0x8f6e58], [3.70, 0x4f7770]].forEach(function (c) {
        bx(g, .43, .04, .43, c[0], FY + .02, -0.52, c[1], { roughness: .94 });
        bx(g, .36, .036, .36, c[0], FY + .044, -0.52, c[1] === 0x8f6e58 ? 0x9b7a63 : 0x55817a, { roughness: .94 });
      });
      cyl(g, .19, .165, .035, 3.24, FY + .028, -0.04, 0xb78a5d, { roughness: .62 }, 22);
      [[3.18, -0.03, 0xb8493a], [3.29, -0.02, 0xc69445], [3.23, -0.10, 0x8ca14d]].forEach(function (f) { ball(g, .042, f[0], FY + .086, f[1], f[2], { roughness: .5 }); });
      // floor lamp and plant in the nook corner
      cyl(g, .17, .20, .035, 3.84, FY + .018, -1.38, 0x302724, { roughness: .6 }, 20);
      cylBetween(g, 3.84, FY + .03, -1.38, 3.84, 1.46, -1.38, .017, brass, metalOpt, 10);
      cyl(g, .16, .22, .25, 3.84, 1.56, -1.38, 0xffe0b4, { emissive: 0xffc27a, emissiveIntensity: .95, roughness: .5 }, 24);
      plant(g, 2.52, -1.40);
      cyl(g, .085, .065, .17, 2.52, .10, -1.40, 0xc6b8a3, { roughness: .55 }, 14);
      // pendant lights above island and dining table
      [[-1.48, 0.05], [-0.80, 0.03], [-0.10, 0.05], [1.85, 0.10]].forEach(function (p) {
        cylBetween(g, p[0], 2.45, p[1], p[0], 2.02, p[1], .008, 0x2a2220, { roughness: .5 }, 6);
        cyl(g, .055, .17, .13, p[0], 1.97, p[1], 0x2f4d4b, { roughness: .4, metalness: .35 }, 18);
        ball(g, .038, p[0], 1.89, p[1], 0xffe5ba, { emissive: 0xffc77f, emissiveIntensity: 1.0, roughness: .4 }, 1, 1.1, 1);
      });
      // warm room lighting
      var l1 = new T.PointLight(0xffd7a3, .55, 5.2); l1.position.set(1.85, 2.02, 0.55); g.add(l1);
      var l2 = new T.PointLight(0xffd1a0, .42, 4.2); l2.position.set(-0.72, 1.95, 0.18); g.add(l2);
      var l3 = new T.PointLight(0xffc98f, .34, 3.0); l3.position.set(3.75, 1.10, -1.05); g.add(l3);
      // steam above the cooking pot (cheap Points, visible with effect 'cook')
      var kfx = new T.Group(); kfx.visible = false; g.add(kfx);
      var stex = radialSprite(64, 'rgba(255,255,255,.52)', 'rgba(255,255,255,.18)', 'rgba(255,255,255,0)');
      var skN = low ? 20 : 30, skp = new Float32Array(skN * 3);
      for (var si = 0; si < skN; si++) {
        skp[si * 3] = -0.05 + (Math.random() - .5) * .22;
        skp[si * 3 + 1] = TOP + .15 + Math.random() * .42;
        skp[si * 3 + 2] = -0.225 + (Math.random() - .5) * .20;
      }
      var skg = new T.BufferGeometry(); skg.setAttribute('position', new T.BufferAttribute(skp, 3));
      var steam = new T.Points(skg, new T.PointsMaterial({ map: stex, color: 0xffffff, size: .24, transparent: true, opacity: .30, depthWrite: false }));
      kfx.add(steam);
      self._kitchenFx = { group: kfx, steam: steam, baseY: TOP + .15, topY: TOP + .62 };
      g.userData.surfaces = {
        island_top: { y: TOP }, sink: { x: -1.85, y: TOP, z: -0.225 },
        dining_top: { x: 2.02, y: DT, z: 0.38 }, nook: { x: 3.25, y: FY + 0.040, z: -0.52 }
      };
      collapseUnitBoxes(g);
      self._kitchen = { geometry: SC, topY: TOP, floorY: FY };
    });

    addGroup('study', function (g) {
      var SG = (root.__MATEO_SCENE_CONST && root.__MATEO_SCENE_CONST.study && root.__MATEO_SCENE_CONST.study.geometry) || {};
      var DESK = SG.desk || { x: 0.0, z: -0.55, w: 2.05, d: 0.75, topY: 0.736 };
      var CHAIR = SG.chair || { x: 0.0, z: 0.02, seatY: 0.44 };
      var FY = SG.floorY || 0.0155, DTOP = DESK.topY || 0.722;
      var low = self._propLow;
      var wood = 0x6b4a35, woodDark = 0x3a2a21, teal = 0x355753, stone = 0xd9d3c7;
      var brass = 0xc8ae78, chrome = 0xcdd7de, black = 0x1b1f24, steel = 0xaeb9c1;
      var woodOpt = { roughness: .62, metalness: .03 }, metalOpt = { roughness: .26, metalness: .78 };
      // floor, rug, back wall & window
      bx(g, 4.8, .031, 3.26, 0.0, 0, -0.165, 0x5c4232, { roughness: .72 });
      for (var plank = -2; plank <= 2; plank++) bx(g, .012, .002, 3.18, plank * .92, FY + .001, -0.165, 0x3e2b21, { roughness: .8 });
      bx(g, 3.10, .016, 2.00, 0.0, FY + .008, -0.30, 0x76685c, { roughness: .95 });
      bx(g, 2.88, .004, 1.80, 0.0, FY + .018, -0.30, 0x9a8a78, { roughness: .95 });
      bx(g, 4.82, 2.62, .08, 0.0, 1.31, -1.82, 0x2a2420, { roughness: .86 });
      bx(g, 4.82, .10, .10, 0.0, 2.60, -1.81, 0x3c3029, { roughness: .7 });
      bx(g, 4.82, .09, .10, 0.0, FY + .045, -1.77, 0x43332b, { roughness: .65 });
      var winPane = new T.Mesh(new T.PlaneGeometry(1.86, 1.24), new T.MeshBasicMaterial({ map: duskWindowTexture(), toneMapped: false }));
      winPane.position.set(-0.36, 1.63, -1.762); g.add(winPane);
      bx(g, 1.96, .05, .07, -0.36, 2.275, -1.755, woodDark);
      bx(g, 1.96, .05, .07, -0.36, .985, -1.755, woodDark);
      [-1.29, -0.36, 0.57].forEach(function (x) { bx(g, .05, 1.32, .07, x, 1.63, -1.755, woodDark); });
      bx(g, 1.70, .035, .05, -0.36, 1.63, -1.755, woodDark);
      // pin board left of window
      bx(g, 1.12, .78, .035, -1.60, 1.58, -1.75, 0x2f2823, { roughness: .7 });
      bx(g, 1.02, .68, .018, -1.60, 1.58, -1.72, 0x8f7b63, { roughness: .95 });
      [[-1.90, 1.76, 0xf1e5c9, .03], [-1.56, 1.70, 0xdde7d4, -.04], [-1.76, 1.42, 0xe7d5c0, .02], [-1.42, 1.45, 0xf0dfcc, .05]].forEach(function (n) {
        bx(g, .23, .20, .006, n[0], n[1], -1.705, n[2], { roughness: .9 }, n[3]);
      });
      // bookshelf right of window
      var BS = SG.bookshelf || { x: 1.48, z: -1.60, w: 0.95, h: 2.08 };
      bx(g, BS.w, BS.h, .34, BS.x + .22, FY + BS.h / 2, BS.z, 0x4c3629, woodOpt);
      bx(g, BS.w - .08, BS.h - .12, .025, BS.x + .22, FY + BS.h / 2, BS.z + .17, 0x2c211c, { roughness: .8 });
      for (var sh = 0; sh < 4; sh++) bx(g, BS.w - .10, .035, .30, BS.x + .22, FY + .36 + sh * .47, BS.z + .04, wood, woodOpt);
      var bookCols = [0x8d4b3f, 0x446a63, 0xc7a770, 0x5b6382, 0x8e7b6c, 0xd8cfbd, 0x7b4e57, 0x3e5d50];
      var seedB = 91;
      function rb() { seedB = seedB * 48271 % 2147483647; return seedB / 2147483647; }
      for (var row = 0; row < 4; row++) {
        var baseY = FY + .39 + row * .47, bx0 = BS.x - .18;
        for (var bi = 0; bi < 7; bi++) {
          var bw = .045 + Math.floor(rb() * 3) * .018, bh = .21 + rb() * .10;
          if (row === 2 && bi > 3) continue;
          bx(g, bw, bh, .18, bx0 + bi * .105, baseY + bh / 2, BS.z + .08, bookCols[(bi + row * 2) % bookCols.length], { roughness: .82 });
          if (rb() < .3) bx(g, bw * .66, .022, .16, bx0 + bi * .105, baseY + bh + .011, BS.z + .08, 0xe9dfc6, { roughness: .85 });
        }
        if (row === 2) {
          bx(g, .24, .16, .20, BS.x + .42, baseY + .08, BS.z + .08, 0x8a674c, { roughness: .7 });
          ball(g, .085, BS.x + .66, baseY + .11, BS.z + .08, 0x5e8a63, { roughness: .85 }, .9, 1.0, .9);
          cyl(g, .055, .047, .11, BS.x + .66, baseY + .035, BS.z + .08, 0xd8d0c2, { roughness: .5 }, 12);
        }
      }
      // desk: walnut top, steel legs, drawers, desk mat, monitor/keyboard/mouse
      var DTH = Number(DESK.thick) || .020;
      bx(g, DESK.w, DTH, DESK.d, DESK.x, DTOP - DTH / 2, DESK.z, wood, woodOpt);
      bx(g, DESK.w - .06, .06, .05, DESK.x, DTOP - .07, DESK.z - DESK.d / 2 + .06, 0x4c3528, woodOpt);
      [-1, 1].forEach(function (sx) {
        var lx = DESK.x + sx * (DESK.w / 2 - .08), lz = DESK.z - DESK.d / 2 + .08;
        bx(g, .055, DTOP - .05, .055, lx, FY + (DTOP - .05) / 2, lz, 0x2a3035, metalOpt);
        bx(g, .055, DTOP - .05, .055, lx, FY + (DTOP - .05) / 2, DESK.z + DESK.d / 2 - .08, 0x2a3035, metalOpt);
        bx(g, .05, .04, DESK.d - .16, lx, DTOP - .075, DESK.z, 0x394147, metalOpt);
      });
      bx(g, .44, .50, .58, DESK.x + DESK.w / 2 - .28, FY + .31, DESK.z + .02, 0x4a3529, woodOpt);
      for (var dr = 0; dr < 3; dr++) {
        bx(g, .40, .13, .025, DESK.x + DESK.w / 2 - .28, FY + .16 + dr * .155, DESK.z + .315, 0x5c4130, woodOpt);
        bx(g, .13, .018, .03, DESK.x + DESK.w / 2 - .28, FY + .19 + dr * .155, DESK.z + .335, brass, metalOpt);
      }
      bx(g, .96, .006, .48, DESK.x + .02, DTOP + .003, DESK.z + .12, 0x2c3438, { roughness: .8 });
      // monitor screen (lit canvas; updated by prop system)
      var MC = SG.monitor || { x: 0.08, z: -0.56, y: DTOP, yaw: 0.10 };
      bx(g, .26, .022, .19, MC.x, DTOP + .011, MC.z + .02, 0x252b30, metalOpt);
      bx(g, .045, .21, .035, MC.x, DTOP + .115, MC.z + .02, 0x2b3238, metalOpt);
      var mframe = bx(g, .67, .405, .036, MC.x, DTOP + .40, MC.z, 0x14181c, { roughness: .32, metalness: .35 });
      mframe.rotation.y = MC.yaw || 0;
      var mc = document.createElement('canvas'); mc.width = 384; mc.height = 216;
      var mctx = mc.getContext('2d');
      mctx.fillStyle = '#0f1720'; mctx.fillRect(0, 0, 384, 216);
      mctx.fillStyle = '#8fd3e8'; mctx.font = '600 16px -apple-system, Arial, sans-serif'; mctx.fillText('Arbeitszimmer · Monitor', 18, 32);
      var mtex = new T.CanvasTexture(mc); if (T.sRGBEncoding !== undefined) mtex.encoding = T.sRGBEncoding;
      mtex.minFilter = T.LinearFilter; mtex.generateMipmaps = false;
      var mscreen = new T.Mesh(new T.PlaneGeometry(.615, .345), new T.MeshBasicMaterial({ map: mtex, toneMapped: false }));
      mscreen.position.set(MC.x, DTOP + .40, MC.z + .021);
      mscreen.rotation.y = MC.yaw || 0; g.add(mscreen);
      // keyboard, mouse, mouse pad, notebook, pen cup, mug, desk lamp
      var keyboard = self._studyKeyboard = new T.Group();
      g.add(keyboard);
      bx(keyboard, .46, .018, .145, 0.06, DTOP + .012, -0.24, 0x20262b, { roughness: .45, metalness: .2 });
      for (var kr = 0; kr < 3; kr++) bx(keyboard, .41, .005, .012, 0.06, DTOP + .023, -0.283 + kr * .04, 0x3d464e, { roughness: .7 });
      bx(g, .27, .004, .21, .40, DTOP + .006, -0.23, 0x1e2c33, { roughness: .85 });
      var mouse = ball(g, .036, .40, DTOP + .032, -0.23, 0xd9dee2, { roughness: .35, metalness: .1 }, 1.15, .72, 1.52);
      bx(g, .23, .028, .30, -0.63, DTOP + .018, -0.22, 0xd9cdb8, { roughness: .85 }, -.12);
      bx(g, .02, .008, .15, -0.57, DTOP + .04, -0.20, 0x2c3a44, { roughness: .5 }, -.12);
      cyl(g, .045, .040, .095, -0.86, DTOP + .062, -0.30, 0xe7e2d8, { roughness: .35 }, 14);
      cyl(g, .036, .034, .004, -0.86, DTOP + .111, -0.30, 0x3a2418, { roughness: .35 }, 14);
      var mh = new T.Mesh(new T.TorusGeometry(.032, .008, 5, 14), sharedMat(0xe7e2d8, { roughness: .35 }));
      mh.position.set(-0.815, DTOP + .067, -0.30); mh.rotation.y = Math.PI / 2; g.add(mh);
      cyl(g, .040, .040, .09, -0.90, DTOP + .065, -0.66, 0x5b6f75, { roughness: .5 }, 12);
      [-.035, -.012, .012, .036].forEach(function (dx) { cylBetween(g, -0.90 + dx, DTOP + .08, -0.66, -0.90 + dx * 1.5, DTOP + .23, -0.67, .006, 0xd0a14d, { roughness: .5 }, 6); });
      // articulated desk lamp (left corner) with warm glow
      cyl(g, .10, .11, .025, -0.82, DTOP + .014, -0.70, 0x262c30, metalOpt, 18);
      cylBetween(g, -0.82, DTOP + .03, -0.70, -0.71, DTOP + .36, -0.66, .014, brass, metalOpt, 10);
      cylBetween(g, -0.71, DTOP + .36, -0.66, -0.50, DTOP + .49, -0.56, .013, brass, metalOpt, 10);
      var shade = new T.Mesh(new T.CylinderGeometry(.045, .14, .12, 18, 1, true), new T.MeshStandardMaterial({ color: new T.Color(0x2f4a47).convertSRGBToLinear(), roughness: .45, metalness: .3 }));
      shade.position.set(-0.46, DTOP + .44, -0.55); shade.rotation.z = .55; g.add(shade);
      ball(g, .036, -0.44, DTOP + .40, -0.55, 0xffe0b0, { emissive: 0xffbf72, emissiveIntensity: 1.0, roughness: .4 });
      var dlight = new T.PointLight(0xffcc8a, .46, 2.4); dlight.position.set(-0.42, DTOP + .40, -0.46); g.add(dlight);
      self._studyDesk = { monitorCanvas: mc, monitorCtx: mctx, monitorTex: mtex, monitorMat: mscreen.material,
        monitorX: MC.x, monitorZ: MC.z, monitorY: DTOP + .40, deskTopY: DTOP, deskZ: DESK.z };
      // ergonomic office chair (seat top matches seated anchor; 5-star base, gas lift, armrests, mesh back)
      var CHX = CHAIR.x, CHZ = CHAIR.z, SEAT = CHAIR.seatY || 0.44;
      for (var st = 0; st < 5; st++) {
        var sa = st * Math.PI * 2 / 5 + .3;
        cylBetween(g, CHX, FY + .055, CHZ, CHX + Math.cos(sa) * .30, FY + .035, CHZ + Math.sin(sa) * .30, .020, 0x262c31, { roughness: .4, metalness: .45 }, 8);
        ball(g, .032, CHX + Math.cos(sa) * .30, FY + .032, CHZ + Math.sin(sa) * .30, 0x15191c, { roughness: .5 });
      }
      cyl(g, .036, .044, .37, CHX, FY + .24, CHZ, 0x333a40, metalOpt, 14);
      var studySeatA = bx(g, .46, .075, .45, CHX, SEAT - .042, CHZ, 0x3c6260, { roughness: .82 }); studySeatA.userData.keep = true;
      var studySeatB = bx(g, .42, .035, .41, CHX, SEAT - .004, CHZ, 0x4c7672, { roughness: .86 }); studySeatB.userData.keep = true;
      self._studyChairSeat = { parts: [{ m: studySeatA, y: SEAT - .042 }, { m: studySeatB, y: SEAT - .004 }], top: SEAT + .0135, base: SEAT };
      // backrest: slim frame + mesh panel behind the seated avatar (toward camera)
      bx(g, .045, .62, .045, CHX, FY + .60, CHZ + .27, 0x2e343a, metalOpt);
      bx(g, .46, .055, .055, CHX, SEAT + .03, CHZ + .255, 0x2e343a, metalOpt);
      var backFrame = bx(g, .44, .56, .035, CHX, SEAT + .34, CHZ + .275, 0x30383d, { roughness: .45, metalness: .35 });
      backFrame.rotation.x = -.08;
      var backMesh = bx(g, .40, .50, .012, CHX, SEAT + .34, CHZ + .295, 0x4f6d6b, { roughness: .9 });
      backMesh.rotation.x = -.08;
      [-1, 1].forEach(function (sx) {
        bx(g, .04, .19, .04, CHX + sx * .25, SEAT + .14, CHZ + .02, 0x2c3237, metalOpt);
        bx(g, .055, .035, .24, CHX + sx * .25, SEAT + .235, CHZ + .01, 0x2c3237, metalOpt);
      });
      // side cabinet, floor lamp, plant, extra books/binders
      bx(g, .52, .62, .46, -1.88, FY + .31, -1.28, 0x4d372a, woodOpt);
      for (var sd = 0; sd < 2; sd++) {
        bx(g, .46, .27, .02, -1.88, FY + .17 + sd * .30, -1.04, 0x5f4432, woodOpt);
        bx(g, .12, .018, .03, -1.88, FY + .20 + sd * .30, -1.02, brass, metalOpt);
      }
      cyl(g, .035, .045, .30, -1.88, FY + .77, -1.28, 0x4c7b59, { roughness: .85 }, 12);
      for (var pl = 0; pl < 4; pl++) ball(g, .12, -1.88 + Math.cos(pl * 1.5) * .08, FY + .98 + (pl % 2) * .10, -1.28 + Math.sin(pl * 1.5) * .07, 0x5e8f63, { roughness: .85 }, .65, 1.05, .45);
      // corner floor lamp
      cyl(g, .16, .19, .035, 1.93, FY + .018, -1.34, 0x2e2621, { roughness: .6 }, 20);
      cylBetween(g, 1.93, FY + .03, -1.34, 1.93, 1.42, -1.34, .016, brass, metalOpt, 10);
      cyl(g, .16, .22, .25, 1.93, 1.52, -1.34, 0xffe0b4, { emissive: 0xffc27a, emissiveIntensity: .95, roughness: .5 }, 22);
      // wall clock / frames on left wall area and desk plant
      cyl(g, .105, .105, .022, -0.36, 2.06, -1.62, 0xebe4d7, { roughness: .45 }, 22).rotation.x = Math.PI / 2;
      var warmStudy = new T.PointLight(0xffd0a0, .42, 4.4); warmStudy.position.set(1.75, 1.8, -0.75); g.add(warmStudy);
      var coolStudy = new T.PointLight(0xa9d4e8, .30, 3.4); coolStudy.position.set(-0.30, 1.45, -1.05); g.add(coolStudy);
      g.userData.surfaces = { desk: { y: DTOP, z: DESK.z }, chair: { x: CHX, z: CHZ, y: SEAT } };
      collapseUnitBoxes(g);
      self._study = { geometry: SG, deskTopY: DTOP, floorY: FY };
    });

    addGroup('sauna', function (g) {
      var SM = (root.__MATEO_SCENE_CONST && root.__MATEO_SCENE_CONST.sauna && root.__MATEO_SCENE_CONST.sauna.geometry) || {};
      var FY = SM.floorY || 0.0155;
      var CB = SM.cabin || { x0: -2.22, x1: -0.08, z0: -1.66, z1: 0.38, h: 2.22, glassZ: 0.39 };
      var LB = SM.lowerBench || { x: -1.16, z: -0.79, w: 1.78, d: 0.78, topY: 0.38 };
      var UB = SM.upperBench || { x: -1.16, z: -1.27, w: 1.78, d: 0.48, topY: 0.745 };
      var STV = SM.stove || { x: -0.34, z: -0.26, radius: 0.19, topY: 0.74 };
      var LGS = SM.loungers || [{ id: 'loungerA', x: 0.64, z: 0.08, w: 0.86, len: 2.12, topY: 0.50 },
                                { id: 'loungerB', x: 1.64, z: 0.08, w: 0.86, len: 2.12, topY: 0.50 }];
      var STB = SM.sideTable || { x: 2.24, z: -0.62, y: 0.54, r: 0.14 };
      var SEATDEF = SM.seats || {
        lowerA: { x: -1.55, z: -0.59, anchorZ: -0.47, topY: 0.38, floorY: 0.0155 }, lowerB: { x: -0.77, z: -0.59, anchorZ: -0.47, topY: 0.38, floorY: 0.0155 },
        upperA: { x: -1.55, z: -1.17, anchorZ: -1.08, topY: 0.745, floorY: 0.41 }, upperB: { x: -0.77, z: -1.17, anchorZ: -1.08, topY: 0.745, floorY: 0.41 }
      };
      var low = !!self._propLow;
      // restrained spa palette (few shared materials -> few draw calls after instancing)
      var wood = 0x9c6a43, woodDark = 0x4a3325, woodWarm = 0x7b5135, teak = 0xb08055;
      var slate = 0x3f464a, stone = 0x30363a, stoneLight = 0x6a6f71, cream = 0xe8dfd0;
      var sage = 0x6f8f86, sageDark = 0x4d6b64, steel = 0xaeb8c0, brass = 0xc8ae78;
      var woodOpt = { roughness: .66, metalness: .02 }, darkOpt = { roughness: .76 };
      var metalOpt = { roughness: .28, metalness: .76 };
      var warmStrip = { emissive: 0xffb468, emissiveIntensity: .92, roughness: .5 };
      var rgbSeed = 4711;
      function rnd() { rgbSeed = rgbSeed * 48271 % 2147483647; return rgbSeed / 2147483647; }

      // Procedural PBR wood for the sauna: seamless own cedar albedo, grain
      // bump and roughness variation maps (no external assets, low draw cost).
      var woodCache = {};
      var maxAniso = (self.renderer && self.renderer.capabilities && self.renderer.capabilities.getMaxAnisotropy)
        ? Math.min(8, self.renderer.capabilities.getMaxAnisotropy()) : 4;
      function woodSet(vertical) {
        var key = vertical ? 'v' : 'h';
        if (woodCache[key]) return woodCache[key];
        var N = low ? 192 : 384, TAU = Math.PI * 2;
        function canvas() { var c = document.createElement('canvas'); c.width = c.height = N; return c; }
        var cA = canvas(), cB = canvas(), cR = canvas();
        var xA = cA.getContext('2d'), xB = cB.getContext('2d'), xR = cR.getContext('2d');
        var iA = xA.createImageData(N, N), iB = xB.createImageData(N, N), iR = xR.createImageData(N, N);
        for (var yy = 0; yy < N; yy++) for (var xx = 0; xx < N; xx++) {
          var u = (vertical ? xx : yy) / N, v = (vertical ? yy : xx) / N;
          var warp = .022 * Math.sin(TAU * v * 2 + .4) + .012 * Math.sin(TAU * v * 5 + 1.1)
            + .007 * Math.sin(TAU * (v * 3 + u * 2));
          var g1 = Math.sin(TAU * (u * 7 + warp * 6 + .05));
          var g2 = Math.sin(TAU * (u * 19 - warp * 8 + .13));
          var g3 = Math.sin(TAU * (u * 59 + warp * 13 + .21));
          var tone = .53 + .17 * g1 + .11 * g2 + .055 * g3;
          var streak = Math.pow(Math.max(0, Math.sin(TAU * (u * 13 + warp * 4 + .08 * Math.sin(TAU * v * 2)))), 8);
          var ribbon = Math.pow(Math.max(0, Math.sin(TAU * (u * 5 - warp * 3))), 12);
          tone = Math.max(0, Math.min(1, tone - .20 * streak + .10 * ribbon));
          var pore = .5 + .5 * Math.sin(TAU * (u * 97 + .21 * Math.sin(TAU * v * 11)));
          var n = Math.sin((xx * 12.9898 + yy * 78.233) * 43758.5453) * .5 + .5;
          var idx = (yy * N + xx) * 4;
          var shade = (n - .5) * 6 + (pore - .5) * 5;
          iA.data[idx] = Math.max(0, Math.min(255, 98 + tone * 122 + shade));
          iA.data[idx + 1] = Math.max(0, Math.min(255, 61 + tone * 116 + shade * .85));
          iA.data[idx + 2] = Math.max(0, Math.min(255, 36 + tone * 94 + shade * .65));
          iA.data[idx + 3] = 255;
          var bv = Math.max(0, Math.min(255, 128 + 72 * (.45 * g2 + .40 * g3 - .55 * streak) + (pore - .5) * 18));
          iB.data[idx] = iB.data[idx + 1] = iB.data[idx + 2] = bv; iB.data[idx + 3] = 255;
          var rv = Math.max(112, Math.min(232, 148 + 38 * (1 - tone) + 34 * streak + 18 * (pore - .5)));
          iR.data[idx] = iR.data[idx + 1] = iR.data[idx + 2] = rv; iR.data[idx + 3] = 255;
        }
        xA.putImageData(iA, 0, 0); xB.putImageData(iB, 0, 0); xR.putImageData(iR, 0, 0);
        function mk(c, srgb) {
          var t = new T.CanvasTexture(c);
          t.wrapS = t.wrapT = T.RepeatWrapping;
          if (srgb && T.sRGBEncoding !== undefined) t.encoding = T.sRGBEncoding;
          if (T.LinearMipmapLinearFilter !== undefined) { t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; }
          t.anisotropy = maxAniso; t.needsUpdate = true;
          return t;
        }
        woodCache[key] = { map: mk(cA, true), bump: mk(cB, false), rough: mk(cR, false) };
        return woodCache[key];
      }
      function woodMat(vertical, tint, opts) {
        var set = woodSet(vertical);
        return new T.MeshStandardMaterial(Object.assign({
          color: new T.Color(tint || 0xffffff).convertSRGBToLinear(), map: set.map,
          bumpMap: set.bump, bumpScale: .045, roughnessMap: set.rough,
          roughness: 1.0, metalness: .0
        }, opts || {}));
      }
      var wWallA = woodMat(true, 0xffffff);
      var wWallB = woodMat(true, 0xf0e2d2);
      var wBenchA = woodMat(false, 0xffffff);
      var wBenchB = woodMat(false, 0xead9c5);
      var wTrim = woodMat(false, 0xcbb49d);
      var wDark = woodMat(false, 0x7f6a59);

      // --- floor, back wall and warm plaster behind the rest area ----------
      bx(g, 4.94, .04, 3.26, 0.02, FY - .02, -0.20, slate, { roughness: .84 });
      // slightly lighter slate strip in the rest zone (flush with floor)
      bx(g, 2.15, .006, 2.80, 1.22, FY - .004, -0.10, 0x4a5256, { roughness: .78 });
      bx(g, 4.96, 2.68, .10, 0.02, FY + 1.34, -1.745, 0x23272a, { roughness: .86 });
      bx(g, 4.96, .08, .13, 0.02, FY + 2.69, -1.72, 0x34393c, { roughness: .72 });
      // vertical cedar slat feature wall (rest area, right half)
      var slatStep = low ? .115 : .084;
      for (var sx = 0.10; sx <= 2.33; sx += slatStep) {
        bx(g, low ? .092 : .070, 2.16, .038, sx, FY + 1.14, -1.665, (Math.round(sx / slatStep) % 2) ? wWallA : wWallB);
      }
      // recessed horizontal warm light bar above the slats, plus a slim vertical strip
      bx(g, 2.22, .030, .024, 1.20, FY + 2.255, -1.642, 0xffd39a, warmStrip);
      bx(g, .018, 1.86, .020, 1.23, FY + 1.29, -1.635, 0xffcf92, warmStrip);
      // stone accent strips separating sauna cabin and rest zone
      bx(g, .045, 2.20, .12, 0.065, FY + 1.10, -1.665, stoneLight, { roughness: .55 });

      // --- sauna cabin: wood-lined interior, tiered benches, glass front ----
      // interior lining + slats
      bx(g, 2.18, 2.22, .055, -1.15, FY + 1.11, -1.60, wDark);
      bx(g, .055, 2.22, 2.04, -2.165, FY + 1.11, -0.64, wDark);
      bx(g, .055, 2.22, 2.04, -0.145, FY + 1.11, -0.64, wDark);
      var backStep = low ? .125 : .096, backW = low ? .108 : .084;
      for (var cx = -2.10; cx <= -0.20; cx += backStep) {
        bx(g, backW, 1.97, .030, cx, FY + 1.12, -1.566, (Math.round((cx + 2.1) / .1) % 2) ? wWallA : wWallB);
      }
      var sideStep = low ? .18 : .135, sideW = low ? .158 : .121;
      for (var cz = -1.50; cz <= 0.24; cz += sideStep) {
        bx(g, .030, 1.98, sideW, -2.132, FY + 1.12, cz, (Math.round((cz + 1.5) / .1) % 2) ? wWallB : wWallA);
        bx(g, .030, 1.98, sideW, -0.178, FY + 1.12, cz, (Math.round((cz + 1.5) / .1) % 2) ? wWallB : wWallA);
      }
      // roof slab, ceiling beams and indirect light strip above the cabin
      bx(g, 2.24, .06, 2.10, -1.15, FY + 2.245, -0.64, wDark);
      bx(g, 2.20, .055, .10, -1.15, FY + 2.16, 0.34, wTrim);
      bx(g, 2.06, .026, .032, -1.15, FY + 2.145, -1.53, 0xffcf92, { emissive: 0xffb468, emissiveIntensity: .55, roughness: .5 });
      // flush teak duckboard slats inside the cabin
      for (var dx = -2.02; dx <= -0.18; dx += (low ? .19 : .155)) {
        bx(g, .115, .010, 1.74, dx, FY - .005, -0.63, dx < -1.1 ? wBenchA : wBenchB);
      }
      // glass front, timber frame and door handle
      var frameOpt = woodOpt;
      bx(g, .10, 2.22, .10, -2.185, FY + 1.11, 0.365, wDark);
      bx(g, .10, 2.22, .10, -0.115, FY + 1.11, 0.365, wDark);
      bx(g, 2.16, .10, .10, -1.15, FY + 2.17, 0.365, wDark);
      bx(g, 2.16, .075, .105, -1.15, FY + .040, 0.365, wDark);
      bx(g, .055, 2.02, .06, -1.63, FY + 1.11, 0.375, wTrim);
      // Breite, barrierefreie Türöffnung (x -1,56..-0,16) links neben dem Ofen;
      // das schmale Glasfenster bleibt links davon erhalten.
      bx(g, .52, .045, .06, -1.91, FY + 2.115, 0.375, wTrim);
      var glassMat = new T.MeshPhysicalMaterial({ color: new T.Color(0xd7ecec).convertSRGBToLinear(),
        transparent: true, opacity: .14, roughness: .04, metalness: .0, clearcoat: 1, clearcoatRoughness: .04,
        depthWrite: false, side: T.DoubleSide });
      var glassPane = new T.Mesh(new T.BoxGeometry(.52, 2.00, .014), glassMat);
      glassPane.position.set(-1.91, FY + 1.10, 0.365); g.add(glassPane);
      // subtle reflection diagonal strip on the glass (adds depth without extra cost)
      var sheen = new T.Mesh(new T.PlaneGeometry(.075, 1.72), new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: .08, depthWrite: false }));
      sheen.position.set(-2.04, FY + 1.14, 0.374); sheen.rotation.y = -.28; sheen.rotation.z = .22; g.add(sheen);
      // Türgriff an der freien Glaskante, Schwelle und dezenter Rahmen.
      cyl(g, .014, .016, .34, -0.205, FY + 1.05, 0.42, brass, metalOpt, 12);
      cyl(g, .022, .026, .035, -0.205, FY + 1.05, 0.405, brass, metalOpt, 12);
      [-.26, -.68].forEach(function (hy) { bx(g, .035, .085, .032, -0.185, FY + 1.11 + hy, 0.406, steel, metalOpt); });
      bx(g, .76, .018, .10, -0.545, FY + .006, 0.365, 0x7e5a3e, { roughness: .7 });

      // lower bench: slatted top at topY, front apron and supports
      function benchTop(b, boards) {
        var gap = .008, depth = (b.d - gap * (boards - 1)) / boards;
        for (var i = 0; i < boards; i++) {
          var z = b.z - b.d / 2 + depth / 2 + i * (depth + gap);
          bx(g, b.w, .044, depth, b.x, b.topY - .022, z, i % 2 ? wBenchA : wBenchB);
        }
        bx(g, b.w, .072, .032, b.x, b.topY - .095, b.z + b.d / 2 - .016, wTrim);
      }
      benchTop(LB, low ? 4 : 5);
      bx(g, .07, LB.topY - .06, LB.d - .06, LB.x - LB.w / 2 + .08, FY + (LB.topY - .06) / 2, LB.z, wDark);
      bx(g, .07, LB.topY - .06, LB.d - .06, LB.x + LB.w / 2 - .08, FY + (LB.topY - .06) / 2, LB.z, wDark);
      bx(g, LB.w - .20, .055, .06, LB.x, LB.topY - .085, LB.z - LB.d / 2 + .05, wTrim);
      // thin warm LED strip under the lower bench front lip
      bx(g, LB.w - .28, .018, .016, LB.x, LB.topY - .074, LB.z + LB.d / 2 + .002, 0xffcf92, { emissive: 0xffb25e, emissiveIntensity: .42, roughness: .5 });
      // upper bench (deeper back tier)
      benchTop(UB, low ? 4 : 5);
      bx(g, .07, UB.topY - .06, UB.d - .05, UB.x - UB.w / 2 + .08, FY + (UB.topY - .06) / 2, UB.z, wDark);
      bx(g, .07, UB.topY - .06, UB.d - .05, UB.x + UB.w / 2 - .08, FY + (UB.topY - .06) / 2, UB.z, wDark);
      bx(g, .07, .22, UB.d - .06, UB.x, UB.topY - .13, UB.z, wDark);
      // backrest: three horizontal cedar boards with a concealed warm top strip
      bx(g, UB.w, .135, .040, UB.x, UB.topY + .085, UB.z - UB.d / 2 + .040, wBenchB);
      bx(g, UB.w, .135, .040, UB.x, UB.topY + .245, UB.z - UB.d / 2 + .040, wBenchA);
      bx(g, UB.w, .135, .040, UB.x, UB.topY + .405, UB.z - UB.d / 2 + .040, wBenchB);
      bx(g, UB.w - .18, .018, .026, UB.x, UB.topY + .492, UB.z - UB.d / 2 + .090, 0xffcf92, { emissive: 0xffb468, emissiveIntensity: .42, roughness: .5 });
      // thin folding seat/towel pads, moved in Y to each avatar's actual contact height
      self._saunaSeats = {};
      Object.keys(SEATDEF).forEach(function (slot) {
        var sd = SEATDEF[slot], upper = slot.indexOf('upper') === 0;
        var pad = new T.Mesh(new T.BoxGeometry(upper ? .56 : .58, 1, upper ? .28 : .38),
          sharedMat(upper ? 0xd8cfbf : 0xe3d9c9, { roughness: .95 }));
        pad.scale.y = .03;
        pad.position.set(sd.x, sd.topY + .015, sd.z); g.add(pad);
        self._saunaSeats[slot] = { mesh: pad, baseY: sd.topY + .015, benchTop: sd.topY, baseThick: .03 };
      });
      // folded towel stack on the free upper bench end (right, near the stove side)
      [0, 1, 2].forEach(function (ti) {
        bx(g, .19, .026, .24, -0.36, UB.topY + .014 + ti * .026, -1.34, ti === 1 ? 0xd7cdbd : cream, { roughness: .95 });
      });
      bx(g, .196, .012, .245, -0.36, UB.topY + .075, -1.34, sage, { roughness: .92 });

      // --- sauna stove: slate plinth, stone basket, ember core, guard -------
      cyl(g, STV.radius + .035, STV.radius + .05, .050, STV.x, FY + .025, STV.z, 0x262c2f, { roughness: .72 }, 24);
      cyl(g, .178, .202, .155, STV.x, FY + .130, STV.z, 0x20262a, { roughness: .46, metalness: .55 }, 24);
      cyl(g, .208, .226, .038, STV.x, FY + .225, STV.z, 0x707b82, { roughness: .34, metalness: .82 }, 28);
      for (var rib = 0; rib < 6; rib++) {
        var ra = rib / 6 * Math.PI * 2;
        cylBetween(g, STV.x + Math.cos(ra) * .196, FY + .06, STV.z + Math.sin(ra) * .196,
          STV.x + Math.cos(ra) * .209, FY + .225, STV.z + Math.sin(ra) * .209, .008, 0x8c969d, metalOpt, 8);
      }
      // subdued ember glow between the stones (flickers in _saunaStep)
      var heatCoreMat = new T.MeshStandardMaterial({ color: new T.Color(0x1d1916).convertSRGBToLinear(),
        emissive: new T.Color(0x5a2a12).convertSRGBToLinear(), emissiveIntensity: .08, roughness: .88 });
      var heatCore = new T.Mesh(new T.CylinderGeometry(.072, .086, .085, 20), heatCoreMat);
      heatCore.position.set(STV.x, FY + .285, STV.z); g.add(heatCore);
      // piled sauna stones (two instanced meshes -> two draw calls, warmer variation)
      var stoneGeo = new T.DodecahedronGeometry(.046, 0);
      var stoneMatA = sharedMat(0x4f5558, { roughness: .92 }), stoneMatB = sharedMat(0x6d655e, { roughness: .9 });
      var stN = low ? 26 : 46, stonesA = new T.InstancedMesh(stoneGeo, stoneMatA, stN), stonesB = new T.InstancedMesh(stoneGeo, stoneMatB, stN);
      var stM = new T.Matrix4(), stQ = new T.Quaternion(), stP = new T.Vector3(), stS = new T.Vector3();
      var nA = 0, nB = 0;
      for (var st = 0; st < stN; st++) {
        var ang = st * 2.39996 + rnd() * .5, rad = .018 + rnd() * .155;
        var tier = st % 3, sy = FY + .30 + tier * .055 + rnd() * .035;
        if (tier === 0) rad = Math.min(rad, .135);
        stP.set(STV.x + Math.cos(ang) * rad, sy, STV.z + Math.sin(ang) * rad);
        stQ.setFromEuler(new T.Euler(rnd() * 2, rnd() * 3, rnd() * 2));
        var sc = .76 + rnd() * .44; stS.set(sc * (0.9 + rnd() * .35), sc * (0.72 + rnd() * .3), sc);
        stM.compose(stP, stQ, stS);
        if (st % 2) stonesB.setMatrixAt(nB++, stM); else stonesA.setMatrixAt(nA++, stM);
      }
      stonesA.count = nA; stonesB.count = nB;
      stonesA.instanceMatrix.needsUpdate = true; stonesB.instanceMatrix.needsUpdate = true; g.add(stonesA); g.add(stonesB);
      // upper guard ring + front/side guard rails
      var basketRim = new T.Mesh(new T.TorusGeometry(.188, .012, 6, 26), sharedMat(0x8a959c, { roughness: .3, metalness: .82 }));
      basketRim.rotation.x = Math.PI / 2; basketRim.position.set(STV.x, FY + .565, STV.z); g.add(basketRim);
      [-1, 1].forEach(function (gx) {
        cylBetween(g, STV.x + gx * .25, FY + .05, STV.z + .17, STV.x + gx * .25, FY + .62, STV.z + .17, .010, 0x8f999f, metalOpt, 8);
        cylBetween(g, STV.x + gx * .25, FY + .62, STV.z + .17, STV.x + gx * .25, FY + .62, STV.z - .17, .010, 0x8f999f, metalOpt, 8);
        cylBetween(g, STV.x + gx * .25, FY + .62, STV.z - .17, STV.x + gx * .25, FY + .05, STV.z - .17, .010, 0x8f999f, metalOpt, 8);
      });
      cylBetween(g, STV.x - .25, FY + .50, STV.z + .17, STV.x + .25, FY + .50, STV.z + .17, .009, 0x8f999f, metalOpt, 8);
      var heaterLight = new T.PointLight(0xff8f4f, .50, 3.1); heaterLight.position.set(STV.x, FY + .62, STV.z + .08); g.add(heaterLight);

      // static sauna bucket + Aufgusskelle on the floor beside the heater
      var BX = (SM.bucket && SM.bucket.x) || -0.68, BZ = (SM.bucket && SM.bucket.z) || 0.02;
      cyl(g, .108, .092, .170, BX, FY + .085, BZ, 0x9b6d43, { roughness: .64 }, 20);
      cyl(g, .092, .092, .014, BX, FY + .012, BZ, 0x7a5435, { roughness: .68 }, 18);
      cyl(g, .096, .096, .005, BX, FY + .158, BZ, 0x6c9ba4, { roughness: .12, transparent: true, opacity: .55, depthWrite: false }, 18);
      [FY + .055, FY + .135].forEach(function (by) {
        var band = new T.Mesh(new T.TorusGeometry(.102, .007, 6, 22), sharedMat(steel, metalOpt));
        band.rotation.x = Math.PI / 2; band.position.set(BX, by, BZ); g.add(band);
      });
      var bhandle = new T.Mesh(new T.TorusGeometry(.070, .007, 6, 18, Math.PI), sharedMat(steel, metalOpt));
      bhandle.position.set(BX, FY + .165, BZ); g.add(bhandle);
      cylBetween(g, BX - .02, FY + .175, BZ - .07, BX - .22, FY + .30, BZ - .10, .011, woodWarm, woodOpt, 8);
      var scoop = ball(g, 1, BX - .235, FY + .308, BZ - .105, steel, metalOpt, .048, .022, .058);
      scoop.rotation.z = .25;

      // --- adjacent rest area: two padded wellness loungers ---------------
      LGS.forEach(function (L, li) {
        var x = L.x, z = L.z, w = L.w, len = L.len, top = Number(L.topY) || .50;
        [-1, 1].forEach(function (side) {
          bx(g, .052, .065, len - .06, x + side * (w / 2 - .03), top - .115, z, wTrim);
        });
        // cross slats under the cushion
        for (var k = 0; k < 6; k++) bx(g, w - .08, .028, .085, x, top - .098, z - len / 2 + .17 + k * ((len - .34) / 5), k % 2 ? wBenchA : wBenchB);
        // four tapered legs
        [-1, 1].forEach(function (sx) { [-1, 1].forEach(function (sz) {
          bx(g, .055, top - .10 - FY, .060, x + sx * (w / 2 - .085), FY + (top - .10 - FY) / 2, z + sz * (len / 2 - .14), wDark);
        }); });
        // thick upholstered cushion, top exactly at topY (contact surface)
        bx(g, w - .055, .078, len - .09, x, top - .039, z, li === 0 ? cream : 0xa9b8ae, { roughness: .92 });
        // colour piping along the two long sides (flat, never above contact surface)
        [-1, 1].forEach(function (side) { bx(g, .018, .055, len - .14, x + side * (w / 2 - .035), top - .050, z, sage, { roughness: .92 }); });
        // small rolled towel at the far end (clear of the lying body footprint)
        var roll = cyl(g, .045, .045, .26, x, top + .052, z + len / 2 - .11, cream, { roughness: .95 }, 14);
        roll.rotation.z = Math.PI / 2;
        bx(g, .262, .014, .06, x, top + .052, z + len / 2 - .11, sage, { roughness: .92 });
      });
      // shelf with towels/votives above the loungers
      bx(g, 2.02, .045, .20, 1.24, FY + 1.36, -1.52, wTrim);
      [0.48, 0.72, 0.96].forEach(function (tx) {
        var rollT = cyl(g, .060, .060, .20, tx, FY + 1.45, -1.50, cream, { roughness: .95 }, 14);
        rollT.rotation.x = Math.PI / 2; rollT.rotation.z = Math.PI / 2;
        bx(g, .208, .018, .064, tx, FY + 1.45, -1.50, sage, { roughness: .92 });
      });
      [1.36, 1.62, 1.86].forEach(function (tx, vi) {
        cyl(g, .038, .042, .075 + vi * .012, tx, FY + 1.42 + vi * .006, -1.50, 0xf1e9db, { roughness: .8 }, 12);
        ball(g, .020, tx, FY + 1.474 + vi * .006, -1.50, 0xffce8e, { emissive: 0xffa54e, emissiveIntensity: .9, roughness: .5 });
      });
      var shelfGlow = new T.PointLight(0xffc27a, .38, 2.8); shelfGlow.position.set(1.24, FY + 1.75, -1.25); g.add(shelfGlow);

      // side table with carafe, drinking glasses, folded towels and lantern
      var tbx = STB.x, tbz = STB.z, tby = Number(STB.y) || .54, tbr = Number(STB.r) || .16;
      cyl(g, tbr * .90, tbr * .96, .035, tbx, tby - .0175, tbz, stone, { roughness: .5 }, 24);
      cyl(g, .022, .032, tby - .035 - FY, tbx, FY + (tby - .035 - FY) / 2, tbz, 0x2a3034, metalOpt, 12);
      cyl(g, tbr * .60, tbr * .68, .022, tbx, FY + .011, tbz, 0x2a3034, metalOpt, 20);
      // carafe + two glasses + small candle
      cyl(g, .045, .060, .18, tbx - .055, tby + .092, tbz - .02, 0xd8eef1, { roughness: .08, transparent: true, opacity: .42, depthWrite: false }, 16);
      cyl(g, .032, .045, .09, tbx - .055, tby + .048, tbz - .02, 0x8ecbd4, { roughness: .1, transparent: true, opacity: .55, depthWrite: false }, 14);
      cyl(g, .038, .044, .035, tbx - .055, tby + .195, tbz - .02, 0xcfe2e5, { roughness: .12, transparent: true, opacity: .5 }, 14);
      [[0.075, .035], [0.065, -.065]].forEach(function (gp) {
        cyl(g, .030, .025, .095, tbx + gp[0], tby + .049, tbz + gp[1], 0xd8eef1, { roughness: .08, transparent: true, opacity: .40, depthWrite: false }, 14);
        cyl(g, .025, .022, .060, tbx + gp[0], tby + .033, tbz + gp[1], 0x8ecbd4, { roughness: .1, transparent: true, opacity: .55, depthWrite: false }, 12);
      });
      cyl(g, .042, .048, .052, tbx - .105, tby + .030, tbz - .115, 0x9c7b54, { roughness: .55 }, 14);
      ball(g, .023, tbx - .105, tby + .061, tbz - .115, 0xffce8e, { emissive: 0xffa54e, emissiveIntensity: 1.0, roughness: .5 });
      var candleLight = new T.PointLight(0xffb56a, .30, 2.2); candleLight.position.set(tbx - .11, tby + .09, tbz - .12); g.add(candleLight);
      // folded towels on the table's lower shelf (decorative)
      bx(g, .16, .026, .13, tbx + .01, FY + .30, tbz + .015, cream, { roughness: .95 });
      bx(g, .16, .012, .13, tbx + .01, FY + .321, tbz + .015, sage, { roughness: .95 });
      // tall rest-area plant
      cyl(g, .105, .080, .22, 2.23, FY + .11, 1.09, 0x32383a, { roughness: .7 }, 18);
      cyl(g, .017, .022, .46, 2.23, FY + .43, 1.09, 0x664c35, { roughness: .88 }, 8);
      for (var pl = 0; pl < 5; pl++) {
        var la = pl * 1.25, lr = .10 + (pl % 2) * .045;
        var leaf = ball(g, 1, 2.23 + Math.cos(la) * lr, FY + .62 + (pl % 3) * .09, 1.09 + Math.sin(la) * lr * .72,
          0x5e8668, { roughness: .86 }, .085, .026, .050);
        leaf.rotation.y = la; leaf.rotation.z = .34 * (pl % 2 ? 1 : -1);
      }

      // warm cabin lighting + rest-area lamps (small count, no shadows)
      var cabinLightA = new T.PointLight(0xffc182, .74, 4.6); cabinLightA.position.set(-1.25, FY + 1.98, -0.42); g.add(cabinLightA);
      var cabinLightB = new T.PointLight(0xffa45e, .46, 2.9); cabinLightB.position.set(-0.55, FY + 1.35, 0.04); g.add(cabinLightB);
      var restLight = new T.PointLight(0xffcf9f, .54, 4.9); restLight.position.set(1.50, FY + 1.94, -0.65); g.add(restLight);
      var restCool = new T.PointLight(0xa9d7dd, .18, 3.2); restCool.position.set(0.36, FY + 1.22, 0.82); g.add(restCool);

      // --- subtle heat/steam particles + aufguss burst (two Points systems) --
      var stex = radialSprite(64, 'rgba(255,255,255,.46)', 'rgba(255,255,255,.15)', 'rgba(255,255,255,0)');
      function makeSteam(count, size, spreadX, spreadZ, cy, cz, baseY, topY, warm) {
        var pos = new Float32Array(count * 3);
        for (var i = 0; i < count; i++) {
          pos[i * 3] = cy + (Math.random() - .5) * spreadX;
          pos[i * 3 + 1] = baseY + Math.random() * (topY - baseY);
          pos[i * 3 + 2] = cz + (Math.random() - .5) * spreadZ;
        }
        var geo = new T.BufferGeometry(); geo.setAttribute('position', new T.BufferAttribute(pos, 3));
        var mat = new T.PointsMaterial({ map: stex, color: warm ? 0xfff2df : 0xffffff, size: size, transparent: true,
          opacity: .10, depthWrite: false, blending: T.NormalBlending });
        var pts = new T.Points(geo, mat); g.add(pts); return pts;
      }
      var ambN = low ? 26 : 46;
      var ambientSteam = makeSteam(ambN, low ? .42 : .38, 1.45, 1.15, -0.95, -0.55, 0.60, 2.02, true);
      var burstN = low ? 24 : 54;
      var aufgussSteam = makeSteam(burstN, low ? .48 : .44, .36, .36, STV.x, STV.z, 0.62, 1.92, true);
      aufgussSteam.visible = false;
      self._saunaFx = { ambient: ambientSteam, burst: aufgussSteam, base: { x: -0.95, z: -0.55, y: 0.60, top: 2.02 },
        burstBase: { x: STV.x, z: STV.z, y: 0.62, top: 1.92 }, heaterLight: heaterLight, heatCoreMat: heatCoreMat,
        warmStrip: warmStrip, ambientBaseOpacity: low ? .09 : .11 };

      g.userData.surfaces = {
        lower_bench: { x: LB.x, y: LB.topY, z: LB.z, w: LB.w, d: LB.d },
        upper_bench: { x: UB.x, y: UB.topY, z: UB.z, w: UB.w, d: UB.d },
        stove: { x: STV.x, y: STV.topY, z: STV.z, r: STV.radius },
        loungerA: { x: LGS[0].x, y: LGS[0].topY, z: LGS[0].z, w: LGS[0].w, l: LGS[0].len },
        loungerB: { x: LGS[1].x, y: LGS[1].topY, z: LGS[1].z, w: LGS[1].w, l: LGS[1].len },
        side_table: { x: STB.x, y: STB.y, z: STB.z, r: STB.r }
      };
      self._sauna = { geometry: SM, floorY: FY, lowerBench: LB, upperBench: UB, loungers: LGS };
      collapseUnitBoxes(g);
    });

    // v71: begehbare Wohnung – Flur, Wände mit echten Türöffnungen, Schilder,
    // Bodentextur und dynamische Raumlichter. Die Raumgruppen selbst bleiben
    // unverändert und werden nur im Apartment-Modus auf den Grundriss gesetzt.
    addGroup('apartment', function (g) {
      var L = root.__MATEO_APARTMENT_LAYOUT || null;
      if (!L || !L.corridor) return;
      var C = L.corridor, FY = L.floorY || .0155;
      var x0 = C.x0, x1 = C.x1, z0 = C.z0, z1 = C.z1, cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
      var wood = 0x6b4a35, woodDark = 0x3a2a21, stone = 0x9a8f80, brass = 0xc8ae78;
      // Große Bodenplatte unter der gesamten Wohnung verhindert Lücken zwischen Modulen.
      bx(g, 27.6, .045, 14.9, -2.75, -.035, 7.65, 0x272423, { roughness: .9 });
      // The runner and the timber floor meet the same datum as the rooms.
      var oak = canvasTex(512, 128, function (c, w, h) {
        for (var i = 0; i < 8; i++) {
          c.fillStyle = ['#956c50','#a47a57','#926849','#9d7151'][i%4];
          c.fillRect(0, i*16, w, 16);
          c.fillStyle = 'rgba(49,31,20,.32)';
          c.fillRect(0, i*16, w, 1);
          c.fillRect((i*179)%w, i*16, 1, 16);
          for (var t = 0; t < 5; t++) {
            c.fillStyle='rgba(65,39,19,.09)';
            c.fillRect((i*33+t*83)%w, i*16+2+t*2.7, 85+t*12, 1);
          }
        }
      });
      oak.wrapS = T.RepeatWrapping; oak.repeat.x = 5;
      var decking = new T.Mesh(new T.PlaneGeometry(x1-x0, z1-z0+.12),
        new T.MeshStandardMaterial({map:oak, roughness:.74}));
      decking.rotation.x = -Math.PI/2; decking.position.set(cx, FY-.001, cz); g.add(decking);
      bx(g, 11.6, .004, .91, -3.74, FY + .001, cz, 0x315854, {roughness:.98});
      bx(g, 11.48, .002, .80, -3.74, FY + .004, cz, 0xb79063, {roughness:.98});
      bx(g, 11.43, .002, .75, -3.74, FY + .006, cz, 0x41665f, {roughness:.98});
      // Inward-facing wall panels close the open sides of the room sets.
      // Back faces remain open for the exterior camera and the overview.
      function returnWall(x, za, zb, sign) {
        var panel = new T.Mesh(new T.PlaneGeometry(zb-za, 2.58), sharedMat(0x9b8067,{roughness:.88}));
        panel.rotation.y = sign*Math.PI/2;
        panel.position.set(x,1.29,(za+zb)/2);g.add(panel);
        var inset = new T.Mesh(new T.PlaneGeometry((zb-za)*.64,1.45),
          new T.MeshBasicMaterial({map:duskWindowTexture(),toneMapped:false}));
        inset.rotation.y=panel.rotation.y;
        inset.position.set(x+sign*.012,1.52,(za+zb)/2);g.add(inset);
      }
      returnWall(-3.95,z1,14.18,1); returnWall(6.95,z1,14.18,-1);
      returnWall(-12.82,1.08,z0,1); returnWall(-5.90,1.08,z0,-1);
      returnWall(-15.45,z1,14.18,1); returnWall(-4.55,z1,14.18,-1);
      // End walls and clerestories close the view down both ends of the passage.
      [x0, x1].forEach(function (x) {
        bx(g,.07,2.52,z1-z0,x,1.26,cz,0x92745d);
        var windowPane = new T.Mesh(new T.PlaneGeometry(1.42,1.88),
          new T.MeshBasicMaterial({map:duskWindowTexture(),toneMapped:false}));
        windowPane.rotation.y=x===x0 ? Math.PI/2 : -Math.PI/2;
        windowPane.position.set(x+(x === x0 ? .04 : -.04),1.35,cz);g.add(windowPane);
      });
      // A one-sided ceiling is visible from below, leaving the overhead view open.
      var soffit = new T.Mesh(new T.PlaneGeometry(x1-x0,z1-z0),
        new T.MeshStandardMaterial({color:0xbba68e, roughness:.88}));
      soffit.rotation.x=Math.PI/2;soffit.position.set(cx,2.57,cz);g.add(soffit);
      // Wände am Flur (Segmente aus dem gemeinsamen Layout, Öffnungen bleiben frei).
      (L.obstacles || []).forEach(function (o) {
        if (!/^hall_[ns]_/.test(o.label || '')) return;
        var w = o.x1 - o.x0, d = o.z1 - o.z0, mx = (o.x0 + o.x1) / 2, mz = (o.z0 + o.z1) / 2;
        if (w > 1.65) {
          var face = mz < cz ? 1 : -1;
          var art = canvasTex(256, 192, function (c, width, height) {
            c.fillStyle='#56402c'; c.fillRect(0,0,width,height);
            c.fillStyle='#f0dfc0'; c.fillRect(5,5,246,182);
            c.fillStyle=face>0?'#d18457':'#d5a347'; c.beginPath();
            c.arc(face>0?82:161,76,37,0,Math.PI*2);c.fill();
            ['#b56341','#537a70','#214642'].forEach(function(color,i) {
              c.fillStyle=color;c.beginPath();c.moveTo(20,172);
              for(var x=20;x<=236;x+=3) c.lineTo(x,102+i*23+17*Math.sin(x/47+i*2+face));
              c.lineTo(236,172);c.fill();
            });
          });
          var panel = new T.Mesh(new T.PlaneGeometry(1.02,.765),new T.MeshBasicMaterial({map:art}));
          panel.position.set(mx,1.49,mz+face*(d/2+.009));
          if(face<0)panel.rotation.y=Math.PI;
          g.add(panel);
          bx(g,.72,.025,.06,mx,1.94,mz+face*(d/2+.036),brass,{metalness:.4,roughness:.3});
        }
        bx(g, w, 2.56, d, mx, FY + 1.28, mz, 0x967c67, { roughness: .84 });
        bx(g, w + .02, .055, d + .03, mx, FY + 2.34, mz, wood, { roughness: .62 });
        bx(g, w, .075, d + .025, mx, FY + .055, mz, 0x29231f, { roughness: .7 });
      });
      // Türrahmen, Schwellen und Raumschilder an den Fluröffnungen.
      (L.doors || []).forEach(function (d) {
        var op = d.opening || [0, 0]; var ox0 = op[0], ox1 = op[1], oxm = (ox0 + ox1) / 2;
        var north = d.side === 'north'; var wz = north ? z0 : z1;
        [ox0, ox1].forEach(function (dx) {
          bx(g, .08, 2.32, .13, dx, FY + 1.16, wz, wood, { roughness: .58 });
          bx(g, .09, .055, .15, dx, FY + 2.34, wz, brass, { metalness: .55, roughness: .32 });
        });
        bx(g, ox1 - ox0, .08, .13, oxm, FY + 2.30, wz, wood, { roughness: .58 });
        bx(g, ox1 - ox0, .006, .20, oxm, FY + .002, wz, 0xa89a88, { roughness: .5 });
        bx(g,ox1-ox0,.19,.09,oxm,FY+2.435,wz,0x967c67);
        if (d.room === 'living' || d.room === 'kitchen') return;
        var room = (L.rooms || {})[d.room] || {};
        var label = room.name || d.room;
        try {
          var tex = canvasTex(256, 48, function (c, w, h) {
            c.fillStyle = '#1b1815'; c.fillRect(0, 0, w, h);
            c.strokeStyle = 'rgba(200,174,120,.55)'; c.lineWidth = 2; c.strokeRect(2, 2, w - 4, h - 4);
            c.fillStyle = '#f0e6d6'; c.font = '600 19px -apple-system, Arial, sans-serif';
            c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(label, w / 2, h / 2 + 1);
          });
          var sign = new T.Mesh(new T.PlaneGeometry(.72, .135), new T.MeshBasicMaterial({ map: tex, toneMapped: false }));
          sign.position.set(oxm, FY + 2.47, wz + (north ? .062 : -.062));
          if (!north) sign.rotation.y = Math.PI;
          g.add(sign);
        } catch (e) {}
      });
      // Dezente Flurleuchten und dynamische Raumlampen (Intensität folgt der Tageszeit).
      var roomLights = {};
      var lamps = (L.lighting || {}).roomLamps || {};
      Object.keys(lamps).forEach(function (rid) {
        var cfg = lamps[rid] || {};
        var pl = new T.PointLight(Number(cfg.color) || 0xffd3a0, rid === 'hallway' ? .38 : .30, rid === 'hallway' ? 9.5 : 6.2, 1.6);
        pl.position.set(Number(cfg.x) || 0, Number(cfg.y) || 2.1, Number(cfg.z) || 5.3);
        g.add(pl); roomLights[rid] = pl;
      });
      // sichtbare Lampenkörper im Flur (3 Pendel/Strip-Leuchten, sehr leicht)
      [-10.2, -3.1, 4.0, 7.9].forEach(function (lx) {
        bx(g, 1.15, .035, .12, lx, FY + 2.42, cz, 0xffe2ba, { emissive: 0xffc986, emissiveIntensity: .55, roughness: .45 });
      });
      // v71 Mobil-Detailbudget: vereinfachte farbige Raumflächen + Namen für die
      // Übersicht auf leistungsbegrenzten Geräten (Desktop behält das volle 3D-Overview).
      var pads = new T.Group(); pads.visible = false; g.add(pads);
      var padColors = { living: 0x3f5357, bedroom: 0x5a4235, kitchen: 0x40544c, study: 0x4a463f, sauna: 0x7a5637, fitness: 0x37424b, bathroom: 0x3c4d60 };
      (L.walkable || []).forEach(function (rg) {
        if (!rg || rg.label === 'hallway') return;
        var rw = Math.max(.2, rg.x1 - rg.x0 - .12), rd = Math.max(.2, rg.z1 - rg.z0 - .12);
        var rmx = (rg.x0 + rg.x1) / 2, rmz = (rg.z0 + rg.z1) / 2;
        bx(pads, rw, .014, rd, rmx, .022, rmz, padColors[rg.label] || 0x3f4548, { roughness: .88 });
        var room = (L.rooms || {})[rg.label] || {}; var label = room.name || rg.label;
        if (canvasTex) {
          try {
            var tex = canvasTex(512, 96, function (c, w, h) {
              c.clearRect(0, 0, w, h);
              c.fillStyle = 'rgba(18,16,15,.82)'; c.fillRect(0, 0, w, h);
              c.strokeStyle = 'rgba(200,174,120,.7)'; c.lineWidth = 4; c.strokeRect(4, 4, w - 8, h - 8);
              c.fillStyle = '#f4ead9'; c.font = '700 40px -apple-system, Arial, sans-serif';
              c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(label, w / 2, h / 2 + 2);
            });
            var sm = new T.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, side: T.DoubleSide });
            var sign = new T.Mesh(new T.PlaneGeometry(2.1, .394), sm);
            sign.rotation.x = -Math.PI / 2; sign.position.set(rmx, .036, rmz);
            pads.add(sign);
          } catch (e) {}
        }
      });
      self._apartmentShell = { group: g, roomLights: roomLights, floorY: FY, overviewPads: pads };
    });

    this.sceneName = 'studio';
  };
  Avatar3DClient.prototype._buildRazor = function () {
    var T = root.THREE, g = new T.Group(); g.visible = false;
    var chrome = new T.MeshStandardMaterial({ color: new T.Color(0xd7dee6).convertSRGBToLinear(), metalness: .86, roughness: .24 });
    var grip = new T.MeshStandardMaterial({ color: new T.Color(0x2b567d).convertSRGBToLinear(), metalness: .28, roughness: .5 });
    var handle = new T.Mesh(new T.CylinderGeometry(.008, .011, .105, 10), grip); handle.position.y = .045; g.add(handle);
    var collar = new T.Mesh(new T.CylinderGeometry(.012, .012, .016, 10), chrome); collar.position.y = .101; g.add(collar);
    var head = new T.Mesh(new T.BoxGeometry(.088, .030, .018), grip); head.position.y = .132; g.add(head);
    for (var i = 0; i < 3; i++) {
      var blade = new T.Mesh(new T.BoxGeometry(.080, .0045, .004), chrome); blade.position.set(0, .123 + i * .009, .011); g.add(blade);
    }
    var strip = new T.Mesh(new T.BoxGeometry(.080, .006, .004), new T.MeshStandardMaterial({ color: new T.Color(0x9fd3e8).convertSRGBToLinear(), roughness: .6 })); strip.position.set(0, .137, .011); g.add(strip);
    this.razorGroup = g; this.scene.add(g);
  };
  Avatar3DClient.prototype._applyRazor = function () {
    var g = this.razorGroup; if (!g) return;
    var show = this.sceneEffect === 'shave';
    if (!show) { if (g.visible) g.visible = false; return; }
    var T = root.THREE, hand = this.bones && this.bones['b__R_Hand__'];
    if (!hand) { g.visible = false; return; }
    hand.updateWorldMatrix(true, false);
    if (!this._rzPos) { this._rzPos = new T.Vector3(); this._rzQuat = new T.Quaternion(); this._rzOff = new T.Quaternion().setFromEuler(new T.Euler(-1.05, 0.15, -0.55)); }
    var pos = this._rzPos.set(0.0, 0.070, 0.020).applyMatrix4(hand.matrixWorld);
    hand.getWorldQuaternion(this._rzQuat);
    this._rzQuat.multiply(this._rzOff);
    g.position.copy(pos); g.quaternion.copy(this._rzQuat);
    var s = (this.root && this.root.scale.x) || 1;
    g.scale.setScalar(s);
    g.visible = true;
  };
  Avatar3DClient.prototype.setSceneEffect = function (effect) {
    if (['', 'workout', 'run', 'hair', 'soap', 'rinse', 'bath', 'shave', 'care', 'brush', 'cook', 'sauna', 'aufguss'].indexOf(effect) < 0) effect = '';
    this.sceneEffect = effect;
    if (effect === 'sauna' || effect === 'aufguss') this._saunaT = 0;
    var shower = (effect === 'run' || effect === 'hair' || effect === 'soap' || effect === 'rinse');
    if (shower) {
      if (!this.showerOn || this.showerMode !== effect) this.startShower(effect);
    } else if (this.showerOn) {
      this.stopShower();
      this.sceneEffect = effect;
    }
    var bathOn = (effect === 'bath');
    if (this.bathFx) this.bathFx.visible = bathOn || effect === 'care';
    if (this._bath) {
      if (this._bath.waterMat) this._bath.waterMat.opacity = bathOn ? .70 : .58;
      if (this._bath.ripples) this._bath.ripples.visible = bathOn;
      if (this._bath.bubbles) this._bath.bubbles.visible = bathOn;
      if (this._bath.steam) this._bath.steam.material.opacity = bathOn ? .30 : .08;
    }
    if (bathOn) this.bathT = 0;
    if (this.gymT !== undefined) this.gymT = 0;
    if (this.razorGroup) { this.razorGroup.visible = (effect === 'shave'); if (effect === 'shave') this._applyRazor(); }
    if (this.bathFx && (!this.sceneGroups || !this.sceneGroups.bathroom || !this.sceneGroups.bathroom.visible)) {
      // Scene gets switched by the app; fx visibility is refreshed on the next frame.
    }
    this._groundPose(); this._frame();
    if (this.sceneGroups) {
      // Refresh bath/razor state after the first frame once animation is evaluated.
      this.sceneEffect = effect;
    }
    if (this.active) this._sync();
  };
  Avatar3DClient.prototype._sceneStep = function (dt) {
    var fit = this.sceneGroups && this.sceneGroups.fitness;
    if (fit && fit.visible) this._gymStep(dt);
    var bath = this.sceneGroups && this.sceneGroups.bathroom;
    if (bath && bath.visible) this._bathStep(dt);
    if (this.razorGroup) this._applyRazor();
    if (this._stepStationProps) this._stepStationProps(dt);
    var sauna = this.sceneGroups && this.sceneGroups.sauna;
    if (sauna && sauna.visible && this._saunaStep) this._saunaStep(dt);
  };
  Avatar3DClient.prototype._gymStep = function (dt) {
    var gym = this._gym; if (!gym) return;
    this.gymT += dt;
    var active = this.sceneEffect === 'workout';
    var clip = (this.action && this.action.getClip) ? this.action.getClip() : null;
    var dur = clip && clip.duration ? clip.duration : 8;
    var phase, linear;
    if (active && this.action) {
      linear = this.action.time / Math.max(.1, dur) * Math.PI * 2;
      phase = linear;
    } else {
      linear = this.gymT * 1.15;
      phase = linear;
    }
    var amp = active ? 1 : .16;
    if (gym.beltTex) gym.beltTex.offset.y = (gym.beltTex.offset.y - dt * (active ? 1.35 : .16)) % 1;
    if (gym.rowerFly) gym.rowerFly.rotation.z = -phase * (active ? 2.0 : .5);
    if (gym.rowerSeat) gym.rowerSeat.position.z = -.04 + (active ? Math.sin(phase * 2) * .11 : Math.sin(linear) * .025);
    if (gym.rowerHandle) gym.rowerHandle.position.z = -.22 + (active ? Math.cos(phase * 2) * .035 : Math.cos(linear) * .008);
    if (gym.bikeWheel) gym.bikeWheel.rotation.z = -phase * (active ? 2.6 : .55);
    if (gym.bikeCrank) gym.bikeCrank.rotation.z = phase * (active ? 2.6 : .55);
    if (gym.pressBar) {
      var press = (Math.sin(phase) * .5 + .5) * (active ? .16 : .018);
      gym.pressBar.position.y = gym.pressBaseY + press;
    }
  };
  Avatar3DClient.prototype._bathStep = function (dt) {
    var b = this._bath; if (!b) return;
    this.bathT += dt; var t = this.bathT;
    var active = this.sceneEffect === 'bath';
    var waterY = (b.geom && b.geom.tub && b.geom.tub.waterY) || 0.415;
    var tx = b.tubX != null ? b.tubX : 0.10, tz = b.tubZ != null ? b.tubZ : -0.34;
    if (b.water) {
      b.water.position.y = waterY + Math.sin(t * 1.15) * .0022 + Math.sin(t * 2.3 + .4) * .0008;
    }
    if (b.steam) {
      var sa = b.steam.geometry.attributes.position.array;
      for (var i = 0; i < sa.length; i += 3) {
        sa[i + 1] += dt * (active ? .13 : .06);
        sa[i] += Math.sin((t + i) * .55) * dt * .010;
        if (sa[i + 1] > waterY + 1.12) { sa[i + 1] = waterY + .02; }
      }
      b.steam.geometry.attributes.position.needsUpdate = true;
      if (active) b.steam.material.opacity = .22 + Math.sin(t * .8) * .035;
    }
    if (b.ripples && b.ripples.visible) {
      for (var j = 0; j < b.ripples.children.length; j++) {
        var ring = b.ripples.children[j];
        var p = ((t * .20 + ring.userData.phase) % 1);
        var s = .12 + p * .78;
        ring.scale.set(s * (ring.userData.rx || .8), s * (ring.userData.rz || .4), 1);
        ring.material.opacity = Math.max(0, (1 - p) * .58);
      }
    }
    if (b.bubbles && b.bubbles.visible) {
      for (var k = 0; k < b.bubbles.children.length; k++) {
        var bub = b.bubbles.children[k];
        var q = ((t * .18 + bub.userData.phase) % 1);
        bub.position.y = waterY + .008 + q * .15;
        bub.position.x = bub.userData.bx + Math.sin((t + k) * 1.7) * .008;
        bub.position.z = bub.userData.bz + Math.cos((t + k) * 1.3) * .006;
        bub.material.opacity = .16 + (1 - q) * .46;
      }
    }
    if (b.waterMat) {
      var base = active ? .68 : .56;
      b.waterMat.opacity = base + Math.sin(t * (active ? 2.1 : .95)) * (active ? .035 : .016);
    }
  };
  Avatar3DClient.prototype._saunaStep = function (dt) {
    var sg = this.sceneGroups && this.sceneGroups.sauna;
    if (!sg || !sg.visible) return;
    var fx = this._saunaFx;
    if (!fx) return;
    this._saunaT = (this._saunaT || 0) + Math.max(0, dt || 0);
    var t = this._saunaT || 0;
    var burstOn = this.sceneEffect === 'aufguss';
    var active = burstOn || this.sceneEffect === 'sauna';
    // Ambient heat haze/steam: always present, subtly stronger while sauna runs.
    var amb = fx.ambient;
    if (amb) {
      var aa = amb.geometry.attributes.position.array, A = fx.base;
      for (var i = 0; i < aa.length; i += 3) {
        aa[i + 1] += dt * ((active ? .115 : .070) + ((i / 3) % 5) * .007);
        aa[i] += Math.sin((t + i) * .42) * dt * .014;
        if (aa[i + 1] > A.top) {
          aa[i + 1] = A.y + Math.random() * .12;
          aa[i] = A.x + (Math.random() - .5) * 1.45;
          aa[i + 2] = A.z + (Math.random() - .5) * 1.15;
        }
      }
      amb.geometry.attributes.position.needsUpdate = true;
      amb.material.opacity = fx.ambientBaseOpacity + Math.sin(t * .7) * .012 + (active ? .022 : 0);
    }
    // Aufguss burst: denser swirling steam plume above the heater stones.
    var bst = fx.burst;
    if (bst) {
      var ba = bst.geometry.attributes.position.array, B = fx.burstBase;
      if (burstOn) {
        bst.visible = true;
        for (var j = 0; j < ba.length; j += 3) {
          ba[j + 1] += dt * (.36 + ((j / 3) % 4) * .055);
          var ph = (t * .9 + j * 1.7);
          ba[j] += Math.sin(ph) * dt * .075;
          ba[j + 2] += Math.cos(ph * .8) * dt * .050;
          if (ba[j + 1] > B.top) {
            var an = Math.random() * Math.PI * 2, rr = Math.random() * .10;
            ba[j] = B.x + Math.cos(an) * rr; ba[j + 1] = B.y + Math.random() * .10; ba[j + 2] = B.z + Math.sin(an) * rr;
          }
        }
        bst.geometry.attributes.position.needsUpdate = true;
        bst.material.opacity = .22 + Math.sin(t * 2.3) * .035;
      } else {
        bst.material.opacity = Math.max(0, (bst.material.opacity || 0) - dt * .55);
        if (bst.material.opacity <= .012) bst.visible = false;
      }
    }
    var warm = .38 + Math.sin(t * 1.6) * .04 + Math.sin(t * 3.7) * .015;
    if (burstOn) warm += .24 + Math.sin(t * 5.2) * .06;
    if (fx.heaterLight) fx.heaterLight.intensity = warm;
    if (fx.heatCoreMat) fx.heatCoreMat.emissiveIntensity = (burstOn ? .30 : .08) + Math.sin(t * 2.0) * .02;
  };
  Avatar3DClient.prototype.setScene = function (name) {
    if (!this.sceneGroups || !this.sceneGroups[name]) {
      // Never silently replace an unknown/newly imported scene with the studio.
      this.lastSceneError = 'missingScene:' + String(name || '');
      return false;
    }
    this.lastSceneError = '';
    var previous = this.sceneName;
    var need = this.sceneEffect === 'workout' ? 'fitness' :
      (this.sceneEffect === 'cook' ? 'kitchen' :
      (['bath', 'shave', 'care', 'run', 'hair', 'soap', 'rinse', 'brush'].indexOf(this.sceneEffect) >= 0 ? 'bathroom' :
      (['sauna', 'aufguss'].indexOf(this.sceneEffect) >= 0 ? 'sauna' : '')));
    if (need && need !== name) this.setSceneEffect('');
    this.sceneName = name;
    var groups = this.sceneGroups || {};
    Object.keys(groups).forEach(function (k) { groups[k].visible = (k === name); }, this);
    if (this.bathFx && name !== 'bathroom') this.bathFx.visible = false;
    else if (this.bathFx) this.bathFx.visible = (this.sceneEffect === 'bath' || this.sceneEffect === 'care');
    if (this.razorGroup) this.razorGroup.visible = false;
    if (name !== 'bathroom') this._bathAnchorCurrent = null;
    if (name !== 'bathroom' && name !== 'kitchen' && name !== 'study' && name !== 'sauna') {
      this._viewFocusX = 0; this._viewFocusZ = 0; this._viewCamLift = 0; this._viewCamYaw = 0;
      this._viewCamElev = 0; this._viewFocusY = null;
    }
    this._sceneAnchorCurrent = null;
    if (name !== 'kitchen' && name !== 'study' && name !== 'sauna') {
      if (this._hideActorProp) { this._hideActorProp('primary'); this._hideActorProp('companion'); }
    }
    if (name === 'sauna') this._saunaT = 0;
    this._applyFit();
    if (previous !== name && this.root) this._frame();
    this._groundPose();
    if (!homePose(this)) this._frame();
    this._applyRazor();
    if (this._onSceneChange) this._onSceneChange(name);
    if (this.active) this._sync();
    return true;
  };
  Avatar3DClient.prototype.setAutoFrequency = function (seconds) { this.autoEvery = Math.max(5, Math.min(600, Number(seconds) || 30)); this.autoNext = 0; };
  Avatar3DClient.prototype.setPreferredActivity = function (id) {
    if (typeof id === 'string' && this.clipMap && this.clipMap[id]) this.preferredActivity = id;
  };
  Avatar3DClient.prototype.setDebugPaused = function (paused) {
    this._debugPaused = !!paused;
    if (!this._debugPaused && this.active && !this.raf) this._loop();
  };
  Avatar3DClient.prototype._debugBodyAnalysis = function () {
    var body = this.bodyMesh, T = root.THREE;
    if (!body || !body.skeleton || !body.geometry) return null;
    var pos = body.geometry.attributes.position, si = body.geometry.attributes.skinIndex, sw = body.geometry.attributes.skinWeight;
    if (!si || !sw) return null;
    var v = new T.Vector3(), bones = body.skeleton.bones || [];
    var out = { buttMinY: Infinity, buttBackZ: Infinity, thighMinY: Infinity, thighFrontZ: -Infinity,
      feetMinY: Infinity, handMinY: Infinity, torsoBackZ: Infinity, torsoMinY: Infinity, pelvisY: null, headY: null };
    var pv = new T.Vector3();
    if (this.bones && this.bones['b__Pelvis__']) { this.bones['b__Pelvis__'].getWorldPosition(pv); out.pelvisY = pv.y; out.pelvisZ = pv.z; }
    if (this.bones && this.bones['b__Head__']) { this.bones['b__Head__'].getWorldPosition(pv); out.headY = pv.y; out.headZ = pv.z; }
    for (var i = 0; i < pos.count; i++) {
      var sx = pos.getX(i), sy = pos.getY(i), sz = pos.getZ(i);
      var best = 0, bj = -1;
      for (var k = 0; k < 4; k++) { var w = sw.getComponent ? sw.getComponent(i, k) : sw.array[i * 4 + k]; if (w > best) { best = w; bj = si.getComponent ? si.getComponent(i, k) : si.array[i * 4 + k]; } }
      var bn = (bones[bj] && bones[bj].name) || '';
      var isPelvis = /Pelvis/.test(bn), isThigh = /Thigh/.test(bn), isFoot = /(Foot|Toe)/.test(bn), isHand = /(Hand|Forearm)/.test(bn), isTorso = /(Spine|Chest|Pelvis|Neck)/.test(bn);
      if (!(isPelvis || isThigh || isFoot || isHand || isTorso)) continue;
      body.boneTransform(i, v); v.applyMatrix4(body.matrixWorld);
      if (!out._low || v.y < out._low.y) out._low = { i: i, restY: Math.round(sy * 1000) / 1000, restZ: Math.round(sz * 1000) / 1000, bone: bn, x: Math.round(v.x * 1000) / 1000, y: Math.round(v.y * 1000) / 1000, z: Math.round(v.z * 1000) / 1000 };
      if (isPelvis && sy >= 0.76 && sy <= 1.08) { if (v.y < out.buttMinY) out.buttMinY = v.y; if (v.z < out.buttBackZ) out.buttBackZ = v.z; }
      if (isThigh && sy >= 0.50 && sy <= 0.78) { if (v.y < out.thighMinY) out.thighMinY = v.y; if (v.z > out.thighFrontZ) out.thighFrontZ = v.z; }
      if (isFoot && sy < 0.22) { if (v.y < out.feetMinY) out.feetMinY = v.y; }
      if (isHand) { if (v.y < out.handMinY) out.handMinY = v.y; }
      if (isTorso && sy >= 0.78 && sy <= 1.58 && Math.abs(sx) <= 0.22) {
        if (v.z < out.torsoBackZ) out.torsoBackZ = v.z;
        if (v.y < out.torsoMinY) out.torsoMinY = v.y;
      }
    }
    ['buttMinY','buttBackZ','thighMinY','thighFrontZ','feetMinY','handMinY','torsoBackZ','torsoMinY'].forEach(function (k) { if (!isFinite(out[k])) out[k] = null; else out[k] = Math.round(out[k] * 1000) / 1000; });
    var lu = this.bones && this.bones['b__L_UpperArm__'], ru = this.bones && this.bones['b__R_UpperArm__'];
    if (lu && ru) {
      var lp = new T.Vector3(), rp = new T.Vector3(); lu.getWorldPosition(lp); ru.getWorldPosition(rp);
      var lx = lp.x - rp.x, lz = lp.z - rp.z;
      // forward = lateral(left-right) x up(0,1,0) => (lz, 0, -lx)
      out.facingYaw = Math.round(Math.atan2(lz, -lx) * 1000) / 1000;
    }
    if (out._low) { out.lowest = out._low; out.lowestInLower = this.lowerIndices ? this.lowerIndices.indexOf(out._low.i) : -99; }
    delete out._low;
    if (this.lowerIndices) { var lm2 = Infinity; for (var li = 0; li < this.lowerIndices.length; li++) { var lvi = this.lowerIndices[li]; body.boneTransform(lvi, v); v.applyMatrix4(body.matrixWorld); if (v.y < lm2) lm2 = v.y; } out.lowerMin = Math.round(lm2 * 1000) / 1000; out.lowerCount = this.lowerIndices.length; }
    if (out.pelvisY != null) { out.pelvisY = Math.round(out.pelvisY * 1000) / 1000; out.pelvisZ = Math.round(out.pelvisZ * 1000) / 1000; }
    if (out.headY != null) { out.headY = Math.round(out.headY * 1000) / 1000; out.headZ = Math.round(out.headZ * 1000) / 1000; }
    return out;
  };
  // Diagnostic pose renderer for visual QA (used by local tests/contact sheets).
  // Per-clip arm clearance fixes (v61/v62).  TINISIMS Geste 2 crosses both arms
  // tightly over the belly; the retargeted forearms/hands sank into the torso.
  // Rotate both upper arms 28 degrees outward around the character's forward
  // axis (mirrored signs, in each upper-arm parent's local frame, so the
  // correction follows the leaning torso and applies to primary + companion).
  // Keep the dialogue and gaze, but start the legs from an uncrossed
  // pose on the same retargeted skeleton. Never modify the shared GLB.
  Avatar3DClient.prototype._seatedTracks = function (name, clip, raw) {
    var desk = name === 'k70_laptop_desk';
    var dialogue = /^a2sit_(sitzdialog_0[1-4]|sofaplausch_0[1-4])$/.test(name);
    if (!desk && !dialogue) return clip;
    var source = desk ? clip : raw.a2sit_sofaplausch_02;
    if (!source) return clip;
    if (!desk && !this._retarget.identical) source = this._retargetClip(source);
    var tracks = new Map(source.tracks.map(function (t) { return [t.name, t]; }));
    var copy = clip.clone();
    copy.tracks.forEach(function (track) {
      var match = desk ? /_(UpperArm|Forearm|Hand)__/ : /_(Thigh|Calf|Foot|Toe0)__/;
      if (!match.test(track.name) || !track.name.endsWith('.quaternion')) return;
      var ref = tracks.get(track.name);
      if (!ref) return;
      var sample = ref.createInterpolant();
      for (var k = 0; k < track.times.length; k++) {
        var t = track.times[k] / clip.duration;
        // Omit the large reaching gesture at the loop seam of the desk clip.
        var phase = desk ? .5 - .14 * Math.cos(2*Math.PI*t) : t;
        track.values.set(sample.evaluate(source.duration * phase), 4*k);
      }
    });
    return copy;
  };
  Avatar3DClient.prototype._applyClipArmFixes = function (name, clip) {
    if (!clip || name !== 'tinisims_gesture_02') return clip;
    var T = root.THREE, sk = this._retarget;
    if (!sk || !sk.tgtW0 || !sk.tgtRestPos || !sk.order) return clip;
    var ri = sk.nameToIdx['b__R_UpperArm__'];
    var li = sk.nameToIdx['b__L_UpperArm__'];
    var pi = sk.nameToIdx['b__Pelvis__'];
    var si = sk.nameToIdx['b__Spine2__'];
    if (ri === undefined || li === undefined || pi === undefined || si === undefined) return clip;
    var n = sk.names.length, wpos = new Array(n), wq = new Array(n);
    for (var oi = 0; oi < sk.order.length; oi++) {
      var i = sk.order[oi], p = sk.parentIdx[i];
      wq[i] = new T.Quaternion(sk.tgtW0[i * 4], sk.tgtW0[i * 4 + 1], sk.tgtW0[i * 4 + 2], sk.tgtW0[i * 4 + 3]);
      var lp = new T.Vector3(sk.tgtRestPos[i * 3], sk.tgtRestPos[i * 3 + 1], sk.tgtRestPos[i * 3 + 2]);
      if (p >= 0 && wpos[p]) wpos[i] = wpos[p].clone().add(lp.applyQuaternion(wq[p]));
      else wpos[i] = lp;
    }
    var up = wpos[si].clone().sub(wpos[pi]).normalize();
    var right = wpos[ri].clone().sub(wpos[li]).normalize();
    var fwd = up.clone().cross(right).normalize();
    var bnames = ['b__R_UpperArm__', 'b__L_UpperArm__'];
    var angles = [-28 * Math.PI / 180, 28 * Math.PI / 180];
    var tracks = clip.tracks || [], out = null;
    for (var bi = 0; bi < bnames.length; bi++) {
      var bname = bnames[bi];
      var biIdx = sk.nameToIdx[bname];
      if (biIdx === undefined) continue;
      var bParent = sk.parentIdx[biIdx];
      var bParentQ = bParent >= 0 ? wq[bParent] : new T.Quaternion();
      var bAxis = fwd.clone().applyQuaternion(bParentQ.clone().invert()).normalize();
      var qDeltaB = new T.Quaternion().setFromAxisAngle(bAxis, angles[bi]);
      for (var ti = 0; ti < tracks.length; ti++) {
        var tr = tracks[ti];
        if (tr.name !== bname + '.quaternion' || !tr.values) continue;
        var vals = new Float32Array(tr.values), qOld = new T.Quaternion(), qNew = new T.Quaternion();
        for (var k = 0; k < vals.length; k += 4) {
          qOld.set(vals[k], vals[k + 1], vals[k + 2], vals[k + 3]);
          qNew.copy(qDeltaB).multiply(qOld).normalize();
          vals[k] = qNew.x; vals[k + 1] = qNew.y; vals[k + 2] = qNew.z; vals[k + 3] = qNew.w;
        }
        if (!out) out = tracks.slice();
        out[ti] = new T.QuaternionKeyframeTrack(tr.name, tr.times, vals);
      }
    }
    if (!out) return clip;
    return new T.AnimationClip(clip.name, clip.duration, out);
  };
  Avatar3DClient.prototype._debugArmTorsoRay = function () {
    var body = this.bodyMesh, T = root.THREE;
    if (!body || !body.skeleton || !body.geometry) return null;
    var geom = body.geometry, pos = geom.attributes.position, si = geom.attributes.skinIndex, sw = geom.attributes.skinWeight;
    if (!pos || !si || !sw || !body.boneTransform) return null;
    var bones = body.skeleton.bones || [], v = new T.Vector3();
    var n = pos.count, world = new Array(n), kind = new Uint8Array(n); // 1 torso, 2 right arm, 3 left arm
    for (var i = 0; i < n; i++) {
      var w0 = sw.getX(i), w1 = sw.getY(i), w2 = sw.getZ(i), w3 = sw.getW(i);
      var j = si.getX(i), bw = w0;
      if (w1 > bw) { bw = w1; j = si.getY(i); }
      if (w2 > bw) { bw = w2; j = si.getZ(i); }
      if (w3 > bw) { bw = w3; j = si.getW(i); }
      var bn = (bones[j] && bones[j].name) || '';
      if (/Pelvis|Spine|Neck|Chest/.test(bn) && !/Arm|Hand|Clavicle/.test(bn)) kind[i] = 1;
      else if (/^b__R_(UpperArm|Forearm|Hand)__$/.test(bn)) kind[i] = 2;
      else if (/^b__L_(UpperArm|Forearm|Hand)__$/.test(bn)) kind[i] = 3;
      if (!kind[i]) continue;
      body.boneTransform(i, v); v.applyMatrix4(body.matrixWorld);
      world[i] = [v.x, v.y, v.z];
    }
    var idx = geom.index ? geom.index.array : null;
    var triCount = idx ? Math.floor(idx.length / 3) : Math.floor(n / 3);
    var torso = [], right = [], left = [];
    for (var t = 0; t < triCount; t++) {
      var a = idx ? idx[t * 3] : t * 3, b = idx ? idx[t * 3 + 1] : t * 3 + 1, c = idx ? idx[t * 3 + 2] : t * 3 + 2;
      if (kind[a] === 1 && kind[b] === 1 && kind[c] === 1) torso.push([world[a], world[b], world[c]]);
    }
    for (var q = 0; q < n; q++) {
      if (kind[q] === 2) right.push(world[q]);
      else if (kind[q] === 3) left.push(world[q]);
    }
    function inside(p) {
      // Ray along +X; count triangle crossings using barycentric coordinates in YZ.
      var py = p[1], pz = p[2], cnt = 0;
      for (var ti = 0; ti < torso.length; ti++) {
        var tr = torso[ti], A = tr[0], B = tr[1], C = tr[2];
        var minY = Math.min(A[1], B[1], C[1]), maxY = Math.max(A[1], B[1], C[1]);
        if (py < minY || py > maxY) continue;
        var minZ = Math.min(A[2], B[2], C[2]), maxZ = Math.max(A[2], B[2], C[2]);
        if (pz < minZ || pz > maxZ) continue;
        var d = (B[2] - C[2]) * (A[1] - C[1]) + (C[1] - B[1]) * (A[2] - C[2]);
        if (Math.abs(d) < 1e-12) continue;
        var u = ((B[2] - C[2]) * (py - C[1]) + (C[1] - B[1]) * (pz - C[2])) / d;
        if (u < 0 || u > 1) continue;
        var w = ((C[2] - A[2]) * (py - C[1]) + (A[1] - C[1]) * (pz - C[2])) / d;
        if (w < 0 || u + w > 1) continue;
        var x = u * A[0] + w * B[0] + (1 - u - w) * C[0];
        if (x > p[0]) cnt++;
      }
      return (cnt % 2) === 1;
    }
    function countInside(list) {
      var ins = 0, worst = null;
      for (var k = 0; k < list.length; k++) {
        if (inside(list[k])) { ins++; if (!worst) worst = list[k].map(function (x) { return Math.round(x * 1000) / 1000; }); }
      }
      return { armVerts: list.length, inside: ins, worst: worst };
    }
    return { torsoTris: torso.length, right: countInside(right), left: countInside(left) };
  };
  Avatar3DClient.prototype._debugArmTorso = function () {
    var body = this.bodyMesh, T = root.THREE;
    if (!body || !body.skeleton || !body.geometry) return null;
    var geom = body.geometry, pos = geom.attributes.position, si = geom.attributes.skinIndex, sw = geom.attributes.skinWeight;
    if (!pos || !si || !sw || !body.boneTransform) return null;
    var bones = body.skeleton.bones || [], v = new T.Vector3();
    var torso = [], arm = [];
    var n = pos.count;
    for (var i = 0; i < n; i++) {
      var w0 = sw.getX(i), w1 = sw.getY(i), w2 = sw.getZ(i), w3 = sw.getW(i);
      var j = si.getX(i), bw = w0;
      if (w1 > bw) { bw = w1; j = si.getY(i); }
      if (w2 > bw) { bw = w2; j = si.getZ(i); }
      if (w3 > bw) { bw = w3; j = si.getW(i); }
      var bn = (bones[j] && bones[j].name) || '';
      var isTorso = /Pelvis|Spine|Neck|Head|Clavicle/.test(bn) && !/Arm|Hand/.test(bn);
      var isArm = /^b__R_(UpperArm|Forearm|Hand)__$/.test(bn);
      if (!isTorso && !isArm) continue;
      body.boneTransform(i, v); v.applyMatrix4(body.matrixWorld);
      if (isTorso) torso.push([v.x, v.y, v.z]);
      else arm.push([v.x, v.y, v.z]);
    }
    if (!torso.length || !arm.length) return null;
    var maxDepth = 0, inside = 0, worst = null, band = 0.055;
    for (var a = 0; a < arm.length; a++) {
      var p = arm[a];
      var minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity, cnt = 0;
      for (var b = 0; b < torso.length; b++) {
        var q = torso[b];
        if (Math.abs(q[1] - p[1]) > band) continue;
        if (q[0] < minX) minX = q[0]; if (q[0] > maxX) maxX = q[0];
        if (q[2] < minZ) minZ = q[2]; if (q[2] > maxZ) maxZ = q[2];
        cnt++;
      }
      if (cnt < 4 || maxX - minX < 0.08 || maxZ - minZ < 0.06) continue;
      var cx = (minX + maxX) / 2, cz = (minZ + maxZ) / 2;
      var hx = (maxX - minX) / 2, hz = (maxZ - minZ) / 2;
      var rx = (p[0] - cx) / hx, rz = (p[2] - cz) / hz;
      var d = 1 - Math.sqrt(rx * rx + rz * rz);
      if (d > 0.015) {
        inside++;
        var depth = d * Math.min(hx, hz);
        if (depth > maxDepth) { maxDepth = depth; worst = [Math.round(p[0] * 1000) / 1000, Math.round(p[1] * 1000) / 1000, Math.round(p[2] * 1000) / 1000]; }
      }
    }
    return { armVerts: arm.length, torsoVerts: torso.length, inside: inside,
      maxDepth: Math.round(maxDepth * 1000) / 1000, worst: worst };
  };
  Avatar3DClient.prototype._debugApplyArmFix = function (fix) {
    if (!fix || !this.bones) return;
    var T = root.THREE, bones = this.bones;
    var ru = bones['b__R_UpperArm__'], rf = bones['b__R_Forearm__'], lu = bones['b__L_UpperArm__'];
    var pelvis = bones['b__Pelvis__'], spine2 = bones['b__Spine2__'] || bones['b__Spine1__'];
    if (!ru || !rf || !lu || !pelvis || !spine2) return;
    var pp = new T.Vector3(), sp = new T.Vector3(), lp = new T.Vector3(), rp = new T.Vector3();
    pelvis.getWorldPosition(pp); spine2.getWorldPosition(sp);
    lu.getWorldPosition(lp); ru.getWorldPosition(rp);
    var up = sp.clone().sub(pp).normalize();
    var right = rp.clone().sub(lp).normalize();
    var fwd = up.clone().cross(right).normalize();
    function worldRot(spec) {
      var q = new T.Quaternion();
      if (spec) {
        var qx = new T.Quaternion().setFromAxisAngle(right, (Number(spec.x) || 0) * Math.PI / 180);
        var qy = new T.Quaternion().setFromAxisAngle(up, (Number(spec.y) || 0) * Math.PI / 180);
        var qz = new T.Quaternion().setFromAxisAngle(fwd, (Number(spec.z) || 0) * Math.PI / 180);
        q.copy(qy).multiply(qx).multiply(qz);
      }
      return q;
    }
    function apply(bone, spec) {
      if (!bone || !spec) return;
      var q = worldRot(spec);
      if (q.w === 1 && q.x === 0 && q.y === 0 && q.z === 0) return;
      var pq = new T.Quaternion(); bone.parent.getWorldQuaternion(pq);
      var ql = pq.clone().invert().multiply(q).multiply(pq);
      bone.quaternion.premultiply(ql);
      bone.updateMatrixWorld(true);
    }
    apply(ru, fix.upper);
    apply(rf, fix.fore);
    this.root.updateMatrixWorld(true);
    if (this.bodyMesh && this.bodyMesh.skeleton && this.bodyMesh.skeleton.update) this.bodyMesh.skeleton.update();
    if (this._updateArmFlex) this._updateArmFlex();
  };
  Avatar3DClient.prototype.debugPose = function (name, scene, frac, opts) {
    opts = opts || {};
    if (!this.clipMap || !this.clipMap[name] || !this.sceneGroups || !this.sceneGroups[scene]) return null;
    this.setScene(scene);
    this._restoreLegFold(true);
    this._seatFoldCache = {}; this._sofaFoldCache = {}; this._furnitureFoldCache = {};
    if (this.mixer) this.mixer.stopAllAction();
    this.action = null; this.prevAction = null; this.currentClip = ''; this._playingPose = '';
    this._play(name, 0, 0.016, true);
    if (!this.action) return null;
    var dur = Math.max(0.05, this.action.getClip().duration || 1);
    var f = isFinite(Number(frac)) ? Math.max(0, Math.min(0.999, Number(frac))) : 0.5;
    this.action.time = dur * f;
    if (this.mixer) this.mixer.update(0);
    this._resetFaceForMixer && this._resetFaceForMixer();
    this._debugYawOverride = opts.forceYaw != null ? Number(opts.forceYaw) : null;
    this._groundPose();
    this._debugYawOverride = null;
    if (opts.armFix) this._debugApplyArmFix(opts.armFix);
    var armTorso = this._debugArmTorso ? this._debugArmTorso() : null;
    var armTorsoRay = (opts.armRay && this._debugArmTorsoRay) ? this._debugArmTorsoRay() : null;
    if (opts.deltaY || opts.deltaZ || opts.deltaX) {
      this.root.position.y += Number(opts.deltaY) || 0;
      this.root.position.z += Number(opts.deltaZ) || 0;
      this.root.position.x += Number(opts.deltaX) || 0;
      this.root.updateMatrixWorld(true);
    }
    if (opts.camera && this.camera) {
      var c = opts.camera;
      this.camera.position.set(Number(c.x) || 0, Number(c.y) || 1.2, Number(c.z) || 4.2);
      this.camera.lookAt(Number(c.tx) || 0, Number(c.ty) || 0.8, Number(c.tz) || -1.1);
      this.camera.updateMatrixWorld(true);
    }
    if (this._updateActorProp) this._updateActorProp('primary', name, opts.activityId || '',
      { now: (typeof performance !== 'undefined' ? performance.now() / 1000 : Date.now() / 1000), dt: 0.25 });
    if (this.renderer) this.renderer.render(this.scene, this.camera);
    return { clip: name, scene: scene, pose: homePose(this, name), frac: f,
      metrics: this.getPoseMetrics ? this.getPoseMetrics() : null,
      analysis: this._debugBodyAnalysis ? this._debugBodyAnalysis() : null,
      armTorso: armTorso,
      armTorsoRay: armTorsoRay,
      ground: this._lastGroundDebug || null };
  };
  Avatar3DClient.prototype._autoStep = function (clock, phase) {
    var self = this;
    if (!this.autoOn || this.showerOn || !this.director) return;
    if (this.autoNext <= 0) { this.autoNext = clock + Math.max(8, this.autoEvery * 0.8) * (0.8 + Math.random() * 0.4); return; }
    if (clock < this.autoNext) return;
    this.autoNext = clock + this.autoEvery * (0.7 + Math.random() * 0.6);
    if (phase !== 'idle' || (this.director.action) || this.director.pending) return;
    var byScene = {
      living: ['stand', 'weight_shift', 'relaxed', 'greet', 'breath'],
      sofa: ['seated', 'arms_behind_head', 'crossleg'],
      bedroom: ['reclined', 'breath', 'relaxed'],
      fitness: ['stretch', 'calisthenics_flow', 'yoga_flow', 'balance_flow', 'stretch_flow'],
      bathroom: ['stand', 'relaxed', 'stretch', 'breath', 'think'],
      kitchen: ['k70_island_stand_02', 'k70_counter_clean_01', 'k70_tea_sip_silent', 'stand', 'relaxed'],
      study: ['k70_laptop_desk', 'k70_pc_help_b', 'stand', 'relaxed'],
      sauna: ['seated', 'rascgal_sit_04', 'a2lie_aufwachen_03', 'a2lie_aufwachen_01', 'a2lie_aufwachen_05'],
      studio: ['stand', 'weight_shift', 'stretch', 'laugh', 'talk', 'breath']
    };
    var list = (byScene[this.sceneName] || byScene.studio).filter(function (id) { return !!self.clipMap[id]; });
    if (this.preferredActivity && this.clipMap[this.preferredActivity] && list.indexOf(this.preferredActivity) < 0 && (this.sceneName === 'studio' || this.preferredActivity === this.preferredActivity)) list.unshift(this.preferredActivity);
    if (!list.length) return;
    var pick = list[Math.floor(Math.random() * list.length)];
    var dur = this.clipMap && this.clipMap[pick] ? this.clipMap[pick].duration : 4;
    this.director.play({ id: pick, duration: Math.min(8, dur) }, clock);
  };

  Avatar3DClient.prototype._buildCylinder = function () {
    var T = root.THREE, g = new T.Group(); g.visible = false;
    this.cylH = 2.3; this.cylD = 1.24; this.cylLight = 1; this.virtualCylinder = false; this.az = 0; this.el = 0.02;
    var glassMat = new T.MeshPhysicalMaterial({ color: 0xd9f0ff, transparent: true, opacity: .105, roughness: .02, metalness: 0, clearcoat: 1, clearcoatRoughness: .02, side: T.DoubleSide, depthWrite: false });
    var glass = new T.Mesh(new T.CylinderGeometry(.62, .62, 2.2, 64, 1, true), glassMat);
    glass.position.y = 1.10; g.add(glass);
    var baseMat = new T.MeshStandardMaterial({ color: new T.Color(0x20242a).convertSRGBToLinear(), metalness: .78, roughness: .22 });
    var base = new T.Mesh(new T.CylinderGeometry(.66, .74, .16, 64), baseMat); base.position.y = -.08; g.add(base);
    var baseTop = new T.Mesh(new T.CylinderGeometry(.635, .66, .025, 64), new T.MeshStandardMaterial({ color: new T.Color(0x343c45).convertSRGBToLinear(), metalness: .65, roughness: .2 })); baseTop.position.y = .012; g.add(baseTop);
    var innerFloor = new T.Mesh(new T.CylinderGeometry(.60, .60, .012, 64), new T.MeshStandardMaterial({ color: new T.Color(0x2a2f36).convertSRGBToLinear(), roughness: .35, metalness: .15 })); innerFloor.position.y = .002; g.add(innerFloor);
    var ring = new T.Mesh(new T.TorusGeometry(.625, .016, 8, 64), new T.MeshStandardMaterial({ color: 0xa9dcff, emissive: 0x3b8fe0, emissiveIntensity: .85, metalness: .4, roughness: .2 })); ring.rotation.x = Math.PI / 2; ring.position.y = .03; g.add(ring);
    var top = new T.Mesh(new T.TorusGeometry(.62, .012, 8, 64), new T.MeshStandardMaterial({ color: 0xd6ecff, emissive: 0x4fa8ff, emissiveIntensity: .45, metalness: .4, roughness: .2 })); top.rotation.x = Math.PI / 2; top.position.y = 2.2; g.add(top);
    // subtle glass highlight band
    var highlightMat = new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: .12, side: T.DoubleSide, depthWrite: false });
    var hl = new T.Mesh(new T.CylinderGeometry(.625, .625, 2.05, 20, 1, true, 0.5, 0.16), highlightMat); hl.position.y = 1.12; g.add(hl);
    this.cylGlass = glass; this.cylBase = base; this.cylBaseTop = baseTop; this.cylFloor = innerFloor; this.cylRing = ring; this.cylTop = top; this.cylHighlight = hl; this.virtualCylinderGroup = g; this.scene.add(g);
  };
  Avatar3DClient.prototype._bindOrbit = function () {
    var self = this, c = this.canvas; if (!c || !c.addEventListener) return;
    c.style.touchAction = 'none'; var drag = false, lx = 0, ly = 0;
    c.addEventListener('pointerdown', function (e) { drag = true; lx = e.clientX; ly = e.clientY; try { c.setPointerCapture(e.pointerId); } catch (_) {} });
    c.addEventListener('pointermove', function (e) {
      if (typeof window !== 'undefined' && window.innerWidth) {
        self.pointer.x = Math.max(-1, Math.min(1, (e.clientX / window.innerWidth - .5) * 2));
        self.pointer.y = Math.max(-1, Math.min(1, (e.clientY / window.innerHeight - .5) * 2));
      }
      if (!drag) return;
      self.az -= (e.clientX - lx) * 0.012;
      self.el = Math.max(-.35, Math.min(.6, self.el + (e.clientY - ly) * 0.008));
      lx = e.clientX; ly = e.clientY;
    });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (ev) { c.addEventListener(ev, function () { drag = false; }); });
  };
  Avatar3DClient.prototype.setVirtualCylinder = function (on) {
    if (!this.virtualCylinderGroup) return;
    this.virtualCylinder = !!on; this.virtualCylinderGroup.visible = this.virtualCylinder;
    this._applyFit();
    this._groundPose();
    if (this.virtualCylinder) this._applyOrbit(); else { this.az = 0; this.el = 0.02; this._frame(); }
  };
  Avatar3DClient.prototype.setCylinder = function (h, d) {
    this.cylH = Math.max(1.9, Math.min(3.4, Number(h) || 2.3));
    this.cylD = Math.max(.9, Math.min(2.6, Number(d) || 1.24));
    var r = this.cylD / 2, sy = this.cylH / 2.2, sr = r / .62;
    if (this.cylGlass) { this.cylGlass.scale.set(sr, sy, sr); this.cylGlass.position.y = this.cylH / 2; }
    if (this.cylHighlight) { this.cylHighlight.scale.set(sr, sy, sr); this.cylHighlight.position.y = this.cylH / 2; }
    if (this.cylBase) { this.cylBase.scale.set(sr, 1, sr); this.cylBase.position.y = -.08; }
    if (this.cylBaseTop) { this.cylBaseTop.scale.set(sr, 1, sr); this.cylBaseTop.position.y = .012; }
    if (this.cylFloor) this.cylFloor.scale.set(sr, 1, sr);
    if (this.cylRing) this.cylRing.scale.set(sr, 1, sr);
    if (this.cylTop) { this.cylTop.scale.set(sr, 1, sr); this.cylTop.position.y = this.cylH - .08; }
    this._applyFit(); if (this.virtualCylinder) this._applyOrbit();
  };
  Avatar3DClient.prototype.setLighting = function (v) {
    this.cylLight = Math.max(.2, Math.min(2.5, Number(v) || 1));
    var self = this;
    this.scene.traverse(function (o) {
      if (o.isLight) {
        if (o.userData.base == null) o.userData.base = o.intensity;
        o.intensity = o.userData.base * self.cylLight;
      }
    });
  };
  Avatar3DClient.prototype._applyFit = function () {
    var T = root.THREE;
    if (this.root) {
      var k = 1;
      if (this.virtualCylinder && !homePose(this)) {
        var bx = new T.Box3().setFromObject(this.root), sz = bx.getSize(new T.Vector3());
        k = Math.min((this.cylH * .92) / (sz.y || 1.8), (this.cylD * .92) / Math.max(sz.x, sz.z, .9));
        k = Math.max(.5, Math.min(1.5, k));
      }
      this.root.scale.setScalar(k);
    }
    if (this.sceneGroups) {
      var self = this;
      Object.keys(this.sceneGroups).forEach(function (name) {
        var grp = self.sceneGroups[name]; if (!grp) return;
        if (grp.userData.support) return;
        if (!self.virtualCylinder) { grp.scale.setScalar(1); return; }
        var box = new T.Box3().setFromObject(grp), size = box.getSize(new T.Vector3());
        var sk = Math.min((self.cylD * .94) / Math.max(size.x, size.z, .8), (self.cylH * .92) / Math.max(size.y, .8));
        sk = Math.max(.45, Math.min(1.35, sk));
        grp.scale.setScalar(sk);
      });
    }
  };
  Avatar3DClient.prototype._applyOrbit = function () {
    if (!this.camera) return;
    if (this.camera.fov !== 32) { this.camera.fov = 32; this.camera.updateProjectionMatrix(); }
    var fov = 32 * Math.PI / 180;
    var aspect = this.camera.aspect || 0.75;
    var vdist = (this.cylH * 0.96) / (2 * Math.tan(fov / 2));
    var hfov = 2 * Math.atan(Math.tan(fov / 2) * aspect);
    var hdist = (this.cylD * 0.96) / (2 * Math.tan(hfov / 2));
    // Extra framing margin so wide/tall animations never crop at the cylinder edges.
    var dist = Math.max(vdist, hdist, 1.6) * 1.30 + 0.16;
    var cy = this.cylH * 0.47;
    var tilt = this.el;
    if (homePose(this)) {
      dist = Math.max(vdist, hdist) * 1.17 + .28;
      if (homePose(this, this.currentClip) !== 'floor') tilt += .58;
    }
    this.camera.position.set(Math.sin(this.az) * dist, cy + Math.sin(tilt) * dist * 0.45, Math.cos(this.az) * dist);
    this.camera.lookAt(0, cy, 0);
  };
  root.Avatar3DClient = Avatar3DClient;
  root.Avatar3DInternals = { poseFor: poseFor, homePose: homePose, furniturePenetration: furniturePenetration };
})(typeof window !== 'undefined' ? window : globalThis);
